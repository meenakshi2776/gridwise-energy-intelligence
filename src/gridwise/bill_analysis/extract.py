"""Get text out of an uploaded bill. Files are handled in memory and never written to disk."""

import io
import shutil
import subprocess
from dataclasses import dataclass

import pdfplumber
import pypdfium2
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfplumber.utils.exceptions import PdfminerException
from PIL import Image, ImageOps, UnidentifiedImageError

from gridwise.config import MAX_PDF_PAGES, MAX_UPLOAD_MB

SIGNATURES = {b"%PDF-": "pdf", b"\xff\xd8\xff": "image", b"\x89PNG\r\n\x1a\n": "image"}
MIN_TEXT_CHARACTERS = 60
MAX_PIXELS = 40_000_000
OCR_WIDTH = 1700
OCR_TIMEOUT_SECONDS = 90


class BillFileError(ValueError):
    """The file cannot be read. The message is shown to the user."""


@dataclass
class ExtractedText:
    text: str
    used_ocr: bool


def file_kind(content: bytes) -> str:
    """Identify the file from its contents, not its name."""
    if not content:
        raise BillFileError("The file is empty.")
    if len(content) > MAX_UPLOAD_MB * 1024 * 1024:
        raise BillFileError(f"The file is larger than {MAX_UPLOAD_MB} MB.")
    for signature, kind in SIGNATURES.items():
        if content.startswith(signature):
            return kind
    raise BillFileError("This is not a PDF, JPG or PNG file.")


def ocr_available() -> bool:
    return shutil.which("tesseract") is not None


def _ocr(image: Image.Image) -> str:
    if not ocr_available():
        raise BillFileError("This file needs text recognition, which is not installed here. Enter the bill manually.")
    image = ImageOps.exif_transpose(image).convert("L")
    if image.width != OCR_WIDTH:
        image = image.resize((OCR_WIDTH, round(image.height * OCR_WIDTH / image.width)), Image.LANCZOS)
    image = ImageOps.autocontrast(image)
    # Piped through stdin so that the bill never touches the disk.
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", compress_level=1)
    try:
        result = subprocess.run(
            ["tesseract", "stdin", "stdout", "--psm", "6"],
            input=buffer.getvalue(), capture_output=True, timeout=OCR_TIMEOUT_SECONDS, check=True,
        )
    except subprocess.TimeoutExpired as error:
        raise BillFileError("Reading the image took too long. Try a smaller or clearer picture.") from error
    except subprocess.CalledProcessError as error:
        raise BillFileError("The text in this picture could not be read. Enter the bill manually.") from error
    return result.stdout.decode("utf-8", errors="replace")


def _read_image(content: bytes) -> ExtractedText:
    try:
        image = Image.open(io.BytesIO(content))
        if image.width * image.height > MAX_PIXELS:
            raise BillFileError("The picture is too large. Resize it to under 40 megapixels.")
        image.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
        raise BillFileError("The picture is damaged or incomplete.") from error
    return ExtractedText(_ocr(image), used_ocr=True)


def _read_pdf(content: bytes) -> ExtractedText:
    try:
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            if len(pdf.pages) > MAX_PDF_PAGES:
                raise BillFileError(f"The PDF has more than {MAX_PDF_PAGES} pages. Upload just the bill.")
            text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    except PdfminerException as error:
        if error.args and isinstance(error.args[0], PDFPasswordIncorrect):
            raise BillFileError("The PDF is password protected. Save an unlocked copy and upload that.") from error
        raise BillFileError("The PDF is damaged and cannot be opened.") from error
    if len(text.strip()) >= MIN_TEXT_CHARACTERS:
        return ExtractedText(text, used_ocr=False)

    # Little or no text layer, so this is a scan.
    document = pypdfium2.PdfDocument(content)
    try:
        pages = [_ocr(document[i].render(scale=2.5).to_pil()) for i in range(min(len(document), 2))]
    finally:
        document.close()
    return ExtractedText("\n".join(pages), used_ocr=True)


def extract_text(content: bytes) -> ExtractedText:
    return _read_pdf(content) if file_kind(content) == "pdf" else _read_image(content)
