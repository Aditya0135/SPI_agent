"""Read PDF text layers and fall back to local OCR page by page."""

import io
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import pypdfium2 as pdfium
from PIL import Image, ImageOps, ImageSequence

_AMOUNT_LABEL = re.compile(
    r"\b(?:amount (?:applied|paid|due)|total (?:payment|billed|due)|"
    r"claimed (?:deduction|amount)|payment amount)\b",
    re.IGNORECASE,
)
_MONEY_VALUE = re.compile(r"(?:\b(?:EUR|USD|GBP)\s*|[€$£]\s*)\d|\d[.,]\d{2}\b", re.IGNORECASE)


@dataclass(frozen=True)
class PageText:
    number: int
    method: Literal["pdf_text", "ocr"]
    text: str


def _clean(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n").strip()


def _has_large_image(page: pdfium.PdfPage) -> bool:
    page_left, page_bottom, page_right, page_top = page.get_bbox()
    page_area = (page_right - page_left) * (page_top - page_bottom)

    for image in page.get_objects(filter=[pdfium.raw.FPDF_PAGEOBJ_IMAGE]):
        left, bottom, right, top = image.get_bounds()
        width = max(0, min(right, page_right) - max(left, page_left))
        height = max(0, min(top, page_top) - max(bottom, page_bottom))
        if page_area > 0 and width * height >= 0.6 * page_area:
            return True

    return False


def _usable_pdf_text(page: pdfium.PdfPage, text: str) -> bool:
    alphanumeric = sum(char.isalnum() for char in text)
    if alphanumeric < 35 or text.count("\ufffd") > alphanumeric / 10:
        return False

    # A scanned page can have a selectable footer on top of a full-page image.
    return alphanumeric >= 160 or not _has_large_image(page)


def _tesseract(png: bytes, language: str, page_segmentation_mode: str) -> str:
    executable = os.environ.get("SPI_TESSERACT_CMD", "tesseract")

    try:
        result = subprocess.run(
            [executable, "stdin", "stdout", "-l", language, "--psm", page_segmentation_mode],
            input=png,
            capture_output=True,
            timeout=120,
            check=False,
        )
    except FileNotFoundError as error:
        raise RuntimeError(
            "Tesseract was not found. Add it to PATH or set SPI_TESSERACT_CMD."
        ) from error
    except subprocess.TimeoutExpired as error:
        raise RuntimeError("Tesseract timed out while reading a page.") from error

    if result.returncode:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"Tesseract failed for language {language}: {detail}")

    return _clean(result.stdout.decode("utf-8", errors="replace"))


def _ocr_image(image: Image.Image, language: str) -> str:
    with io.BytesIO() as buffer:
        image.save(buffer, format="PNG")
        png = buffer.getvalue()

    text = _tesseract(png, language, "3")
    if _AMOUNT_LABEL.search(text) and not _MONEY_VALUE.search(text):
        # A single-block layout can recover the amount column of a ruled form.
        fallback = _tesseract(png, language, "6")
        if _MONEY_VALUE.search(fallback):
            return fallback
    return text


def read_pdf(
    path: Path,
    *,
    ocr_language: str = "eng",
    force_ocr: bool = False,
) -> list[PageText]:
    pages = []
    with pdfium.PdfDocument(path) as document:
        for number, page in enumerate(document, start=1):
            try:
                native_text = ""
                if not force_ocr:
                    text_page = page.get_textpage()
                    try:
                        native_text = _clean(text_page.get_text_bounded(errors="replace"))
                    finally:
                        text_page.close()

                    if _usable_pdf_text(page, native_text):
                        pages.append(PageText(number, "pdf_text", native_text))
                        continue

                bitmap = page.render(scale=4)
                try:
                    with bitmap.to_pil() as image:
                        ocr_text = _ocr_image(image, ocr_language)
                finally:
                    bitmap.close()

                if ocr_text:
                    pages.append(PageText(number, "ocr", ocr_text))
                else:
                    method = "pdf_text" if native_text else "ocr"
                    pages.append(PageText(number, method, native_text))
            finally:
                page.close()

    return pages


def read_image(path: Path, *, ocr_language: str = "eng") -> list[PageText]:
    pages = []
    with Image.open(path) as document:
        for number, frame in enumerate(ImageSequence.Iterator(document), start=1):
            with ImageOps.exif_transpose(frame) as oriented, oriented.convert("RGB") as image:
                pages.append(PageText(number, "ocr", _ocr_image(image, ocr_language)))
    return pages


def combine_pages(pages: list[PageText]) -> str:
    if not any(char.isalnum() for page in pages for char in page.text):
        raise ValueError("No readable document text was recovered.")

    return "\n\n".join(f"--- Page {page.number} ---\n{page.text}" for page in pages)
