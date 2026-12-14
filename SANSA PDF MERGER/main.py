import ctypes
import sys
from datetime import date
from pathlib import Path
 
from PySide6.QtCore import QUrl, Qt, Signal
from PySide6.QtGui import QDesktopServices, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QProgressBar, QPushButton,
    QRadioButton, QVBoxLayout, QWidget,
)

from merger import SUPPORTED_EXTS, MergeError, merge_files

ASSETS = Path(__file__).parent / "assets"
FILE_FILTER = "Documents (*.pdf *.jpg *.jpeg *.png);;PDF files (*.pdf)"

# SANSA logo colours
NAVY, BLUE, SKY, BG, BORDER, MUTED = "#1A315C", "#005292", "#1383C6", "#F1F4F8", "#D5DCE8", "#45587B"

STYLE = f"""
QMainWindow, QWidget#root {{ background: {BG}; }}
QLabel {{ color: {NAVY}; font-size: 14px; }}
QLabel#title {{ font-size: 22px; font-weight: 700; }}
QLabel#hint {{ color: {MUTED}; font-size: 13px; }}
QRadioButton {{ color: {NAVY}; font-size: 14px; spacing: 8px; }}
QRadioButton::indicator {{ width: 14px; height: 14px; border-radius: 8px; border: 2px solid {BORDER}; background: white; }}
QRadioButton::indicator:checked {{ border: 2px solid {SKY}; background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5, stop:0 {SKY}, stop:0.55 {SKY}, stop:0.6 white, stop:1 white); }}
QLineEdit {{ background: white; border: 1px solid {BORDER}; border-radius: 8px; padding: 8px 10px; color: {NAVY}; }}
QListWidget {{ background: white; border: 1px solid {BORDER}; border-radius: 12px; padding: 4px; font-size: 14px; color: {NAVY}; }}
QListWidget::item {{ padding: 8px; border-radius: 6px; }}
QListWidget::item:selected {{ background: {SKY}; color: white; }}
QPushButton {{ background: white; color: {NAVY}; border: 1px solid {BORDER}; border-radius: 8px; padding: 9px 16px; font-size: 14px; }}
QPushButton:hover {{ background: #E3F0F9; }}
QPushButton:disabled {{ color: #9AA6BC; background: #EAEFF5; }}
QPushButton#primary {{ background: {NAVY}; color: white; border: 1px solid {NAVY}; font-weight: 600; }}
QPushButton#primary:hover {{ background: {BLUE}; }}
QPushButton#primary:disabled {{ background: #A9B5CC; border-color: #A9B5CC; }}
QProgressBar {{ border: none; background: {BORDER}; height: 8px; border-radius: 4px; }}
QProgressBar::chunk {{ background: {SKY}; border-radius: 4px; }}
QStatusBar {{ color: {MUTED}; }}
"""


class FileList(QListWidget):
    """Reorderable list that also accepts files dragged in from Explorer."""

    filesDropped = Signal(list)

    def __init__(self):
        super().__init__()
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setAcceptDrops(True)
        self.setAlternatingRowColors(False)

    def dragEnterEvent(self, e):
        e.acceptProposedAction() if e.mimeData().hasUrls() else super().dragEnterEvent(e)

    def dragMoveEvent(self, e):
        e.acceptProposedAction() if e.mimeData().hasUrls() else super().dragMoveEvent(e)

    def dropEvent(self, e):
        if e.mimeData().hasUrls():
            self.filesDropped.emit([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])
            e.acceptProposedAction()
        else:
            super().dropEvent(e)

    def paths(self):
        return [self.item(i).data(Qt.UserRole) for i in range(self.count())]

# 1. Tell Windows to use your custom taskbar icon instead of Python's default
myappid = 'sansa.pdfmerger.app.1.0'
ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)

# 2. Resolve the assets path for both development and PyInstaller
if getattr(sys, 'frozen', False):
  BASE_DIR = Path(sys._MEIPASS)
else:
  BASE_DIR = Path(__file__).resolve().parent

ASSETS = BASE_DIR / 'assets'


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SANSA PDF merger")
        #self.setWindowIcon(self._create_square_icon(str(ASSETS / "sansa-logo.png")))
        self.setWindowIcon(QIcon(str(ASSETS / 'sansa-logo.ico')))
        self.resize(520, 640)
        self.last_dir = str(Path.home())

        root = QWidget(objectName="root")
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(24, 20, 24, 12)
        layout.setSpacing(14)

        # Header
        logo = QLabel()
        logo.setPixmap(QPixmap(str(ASSETS / "sansa-logo.png")).scaledToHeight(56, Qt.SmoothTransformation))
        layout.addWidget(logo)
        layout.addWidget(QLabel("PDF merger", objectName="title"))

        # Mode: several files at once, or one at a time
        self.multiple = QRadioButton("Multiple documents")
        self.single = QRadioButton("Single document")
        self.multiple.setChecked(True)
        group = QButtonGroup(self)
        group.addButton(self.multiple)
        group.addButton(self.single)
        modes = QHBoxLayout()
        modes.addWidget(self.multiple)
        modes.addWidget(self.single)
        modes.addStretch()
        layout.addLayout(modes)
        self.hint = QLabel(objectName="hint")
        layout.addWidget(self.hint)
        self.multiple.toggled.connect(self._update_hint)
        self._update_hint()

        # Upload row
        row = QHBoxLayout()
        row.addWidget(QLabel("Upload documents:"))
        self.path_box = QLineEdit(readOnly=True, placeholderText="No files selected")
        row.addWidget(self.path_box, 1)
        self.upload_btn = QPushButton("Upload")
        self.upload_btn.clicked.connect(self.on_upload)
        row.addWidget(self.upload_btn)
        layout.addLayout(row)

        # File list and ordering controls
        self.list = FileList()
        self.list.filesDropped.connect(self.add_paths)
        self.list.itemSelectionChanged.connect(self._refresh)
        layout.addWidget(self.list, 1)

        tools = QHBoxLayout()
        self.up_btn = QPushButton("Move up")
        self.down_btn = QPushButton("Move down")
        self.remove_btn = QPushButton("Remove")
        self.up_btn.clicked.connect(lambda: self._move(-1))
        self.down_btn.clicked.connect(lambda: self._move(1))
        self.remove_btn.clicked.connect(self.on_remove)
        self.count_label = QLabel(objectName="hint")
        for w in (self.up_btn, self.down_btn, self.remove_btn):
            tools.addWidget(w)
        tools.addStretch()
        tools.addWidget(self.count_label)
        layout.addLayout(tools)

        # Merge / Cancel
        actions = QHBoxLayout()
        self.merge_btn = QPushButton("Merge", objectName="primary")
        self.merge_btn.clicked.connect(self.on_merge)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setToolTip("Clear the list and start over")
        self.cancel_btn.clicked.connect(self.on_cancel)
        actions.addWidget(self.merge_btn, 1)
        actions.addWidget(self.cancel_btn)
        layout.addLayout(actions)

        # Status bar with progress
        self.progress = QProgressBar()
        self.progress.setFixedWidth(160)
        self.progress.setTextVisible(False)
        self.progress.hide()
        self.statusBar().addPermanentWidget(self.progress)
        self._refresh()
    
    
    # Below is the section of the code that you can uncoment if you want to create a square icon from the SANSA logo. This is useful if you want to use the logo as an application icon or in other places where a square aspect ratio is preferred.
    #also uncomment line 78 under the __init__ method to set the window icon using this function.
    """     def _create_square_icon(self, image_path: str) -> QIcon:
        pixmap = QPixmap(image_path)
        # Find the longest side to make a square canvas
        max_dim = max(pixmap.width(), pixmap.height())

        # Create a transparent square pixmap
        square_pixmap = QPixmap(max_dim, max_dim)
        square_pixmap.fill(Qt.GlobalColor.transparent)

        # Draw the original logo centered inside the square
        painter = QPainter(square_pixmap)
        x = (max_dim - pixmap.width( )) //  2
        y = (max_dim - pixmap.height( )) //  2
        painter.drawPixmap(x, y, pixmap)
        painter.end()

        return QIcon(square_pixmap)"""

    
    # ---- helpers
    def _update_hint(self):
        self.hint.setText(
            "Pick several PDFs or photos at once." if self.multiple.isChecked()
            else "Add one document at a time. Click Upload again for the next one."
        )

    def _refresh(self):
        n = self.list.count()
        sel = bool(self.list.selectedItems())
        self.merge_btn.setEnabled(n > 0)
        self.cancel_btn.setEnabled(n > 0)
        self.remove_btn.setEnabled(sel)
        self.up_btn.setEnabled(sel)
        self.down_btn.setEnabled(sel)
        self.count_label.setText(f"{n} {'file' if n == 1 else 'files'}")

    def add_paths(self, paths):
        existing = set(self.list.paths())
        added = skipped = ignored = 0
        for p in paths:
            path = Path(p)
            if path.suffix.lower() not in SUPPORTED_EXTS:
                ignored += 1
            elif str(path) in existing:
                skipped += 1
            else:
                item = QListWidgetItem(path.name)
                item.setData(Qt.UserRole, str(path))
                item.setToolTip(str(path))
                self.list.addItem(item)
                existing.add(str(path))
                added += 1
        if paths:
            self.last_dir = str(Path(paths[0]).parent)
            self.path_box.setText(self.last_dir)
        notes = []
        if skipped:
            notes.append(f"{skipped} already in the list")
        if ignored:
            notes.append(f"{ignored} skipped (only PDF, JPG and PNG are supported)")
        self.statusBar().showMessage(f"Added {added}. " + ", ".join(notes) if notes else f"Added {added}.", 6000)
        self._refresh()

    # ---- actions
    def on_upload(self):
        if self.multiple.isChecked():
            files, _ = QFileDialog.getOpenFileNames(self, "Choose documents", self.last_dir, FILE_FILTER)
        else:
            f, _ = QFileDialog.getOpenFileName(self, "Choose a document", self.last_dir, FILE_FILTER)
            files = [f] if f else []
        if files:
            self.add_paths(files)

    def on_remove(self):
        for item in self.list.selectedItems():
            self.list.takeItem(self.list.row(item))
        self._refresh()

    def _move(self, step):
        rows = sorted(self.list.row(i) for i in self.list.selectedItems())
        if not rows:
            return
        if step < 0 and rows[0] == 0 or step > 0 and rows[-1] == self.list.count() - 1:
            return
        for r in (rows if step < 0 else reversed(rows)):
            item = self.list.takeItem(r)
            self.list.insertItem(r + step, item)
            item.setSelected(True)

    def on_cancel(self):
        if QMessageBox.question(self, "Clear the list?", "Remove all documents from the list?") == QMessageBox.Yes:
            self.list.clear()
            self.path_box.clear()
            self.statusBar().clearMessage()
            self._refresh()

    def on_merge(self):
        paths = self.list.paths()
        default = str(Path(paths[0]).parent / f"merged_{date.today():%Y%m%d}.pdf")
        out, _ = QFileDialog.getSaveFileName(self, "Save merged PDF", default, "PDF files (*.pdf)")
        if not out:
            return
        if not out.lower().endswith(".pdf"):
            out += ".pdf"

        def on_progress(done, total):
            self.progress.setValue(done)
            QApplication.processEvents()

        self.progress.setRange(0, len(paths))
        self.progress.setValue(0)
        self.progress.show()
        self.merge_btn.setEnabled(False)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            pages = merge_files(paths, out, on_progress)
        except MergeError as exc:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "Could not merge", str(exc))
        else:
            QApplication.restoreOverrideCursor()
            box = QMessageBox(self)
            box.setWindowTitle("Merged")
            box.setText(f"Merged {len(paths)} {'file' if len(paths) == 1 else 'files'} into {pages} "
                        f"{'page' if pages == 1 else 'pages'}.")
            box.setInformativeText(out)
            open_btn = box.addButton("Open PDF", QMessageBox.AcceptRole)
            box.addButton("Close", QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() is open_btn:
                QDesktopServices.openUrl(QUrl.fromLocalFile(out))
        finally:
            self.progress.hide()
            self._refresh()


if getattr(sys, 'frozen', False):
  # Path when running as a bundled .exe
  BASE_DIR = Path(sys._MEIPASS)
else:
  # Path when running normally via python main.py
  BASE_DIR = Path(__file__).resolve().parent

ASSETS = BASE_DIR / 'assets'


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    # Setting the icon on the QApplication ensures all dialogs/windows inherit it
    app.setWindowIcon(QIcon(str(ASSETS / 'sansa-logo.ico')))
    win = MainWindow()
    win.show()
    sys.exit(app.exec())



if __name__ == "__main__":
    main()
