# SANSA PDF merger

Merge PDFs and slip photos (JPG, PNG) into one PDF. Photos are rotated upright, shrunk and fitted to A4,
and each source file becomes a bookmark in the merged PDF.

## Run (Windows PowerShell)
```powershell
cd sansa-pdf-merger
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

## Use
- Multiple documents: Upload opens a window where you can pick many files at once.
- Single document: Upload adds one file at a time.
- You can also drag files from Explorer onto the list. Drag rows, or use Move up / Move down, to set the order.
- Merge asks where to save. Cancel clears the list.

## Make a single .exe (optional)
```powershell
pip install pyinstaller
pyinstaller --noconsole --onefile --add-data "assets;assets" --icon assets\sansa-logo.png main.py
```
