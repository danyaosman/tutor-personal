from dataclasses import dataclass
from pathlib import Path


class PDFExtractionError(Exception):
    pass


@dataclass(frozen=True)
class PDFPageText:
    page_number: int
    content: str


def normalize_text(text):
    return " ".join(text.split())


def extract_pdf_pages(file_path):
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise PDFExtractionError("pypdf is not installed.") from exc

    try:
        with open(file_path, "rb") as pdf_file:
            reader = PdfReader(pdf_file)
            pages = []
            for page_index, page in enumerate(reader.pages, start=1):
                page_text = normalize_text(page.extract_text() or "")
                if page_text:
                    pages.append(PDFPageText(page_number=page_index, content=page_text))
    except Exception as exc:
        raise PDFExtractionError("Could not extract text from this PDF.") from exc

    if not pages:
        raise PDFExtractionError("No readable text was found in this PDF.")

    return pages


def extract_text_pages(file_path, chars_per_section=200_000):
    pages = []
    try:
        with open(file_path, "r", encoding="utf-8-sig", errors="replace") as text_file:
            section_number = 1
            while True:
                content = text_file.read(chars_per_section)
                if not content:
                    break
                normalized = normalize_text(content)
                if normalized:
                    pages.append(
                        PDFPageText(
                            page_number=section_number,
                            content=normalized,
                        )
                    )
                    section_number += 1
    except Exception as exc:
        raise PDFExtractionError("Could not extract text from this TXT file.") from exc

    if not pages:
        raise PDFExtractionError("No readable text was found in this TXT file.")
    return pages


def extract_resource_pages(file_path):
    extension = Path(file_path).suffix.lower()
    if extension == ".pdf":
        return extract_pdf_pages(file_path)
    if extension == ".txt":
        return extract_text_pages(file_path)
    raise PDFExtractionError("Only PDF and TXT files are supported.")
