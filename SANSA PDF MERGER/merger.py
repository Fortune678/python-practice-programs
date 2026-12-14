"""PDF merging logic, kept separate from the GUI so it can be tested on its own."""
from __future__ import annotations

import io
import os
from pathlib import Path
from typing import Callable, Optional, Sequence

from PIL import Image, ImageOps
from pypdf import PdfReader, PdfWriter

PDF_EXTS = {".pdf"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png"}
SUPPORTED_EXTS = PDF_EXTS | IMAGE_EXTS

A4_POINTS = (595.0, 842.0)  # portrait A4 in PDF points
MAX_PIXELS = 2000  # downscale big phone photos so the merged PDF stays small


class MergeError(Exception):
    """Raised with a message that is safe to show to the user."""


def _image_to_reader(path: Path) -> PdfReader:
    with Image.open(path) as img:
        img = ImageOps.exif_transpose(img).convert("RGB")  # honour phone rotation
        img.thumbnail((MAX_PIXELS, MAX_PIXELS))
        w, h = img.size
        # Pick a resolution so the image fills an A4 page without overflowing it
        resolution = max(w * 72 / A4_POINTS[0], h * 72 / A4_POINTS[1])
        buf = io.BytesIO()
        img.save(buf, "PDF", resolution=resolution, quality=85)
    buf.seek(0)
    return PdfReader(buf)


def _open(path: Path) -> PdfReader:
    ext = path.suffix.lower()
    if ext in IMAGE_EXTS:
        return _image_to_reader(path)
    reader = PdfReader(str(path))
    if reader.is_encrypted and not reader.decrypt(""):
        raise MergeError(f'"{path.name}" is password protected. Remove the password and try again.')
    return reader


def merge_files(
    paths: Sequence[str | Path],
    output: str | Path,
    progress: Optional[Callable[[int, int], None]] = None,
) -> int:
    """Merge PDFs and images, in order, into one PDF. Returns the page count."""
    out = Path(output).resolve()
    files = [Path(p) for p in paths]
    if not files:
        raise MergeError("Add at least one document first.")
    if any(f.resolve() == out for f in files):
        raise MergeError("The merged file can't have the same name as one of the documents. Choose a new name.")

    writer = PdfWriter()
    for i, path in enumerate(files, start=1):
        try:
            reader = _open(path)
            first_page = len(writer.pages)
            for page in reader.pages:
                writer.add_page(page)
            writer.add_outline_item(path.stem, first_page)  # bookmark per source file
        except MergeError:
            raise
        except Exception as exc:  # unreadable, corrupt or unsupported file
            raise MergeError(f'Could not read "{path.name}". It may be damaged.\n\n{exc}') from exc
        if progress:
            progress(i, len(files))

    tmp = out.with_suffix(out.suffix + ".tmp")
    try:
        with open(tmp, "wb") as fh:
            writer.write(fh)
        os.replace(tmp, out)
    except OSError as exc:
        tmp.unlink(missing_ok=True)
        raise MergeError(f"Could not save the merged file. Is it open in another program?\n\n{exc}") from exc
    return len(writer.pages)
