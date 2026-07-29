"""Build course-scoped, searchable PDFs from the supplied curriculum books.

The source directory is identified by page counts because the supplied filenames
contain locale-sensitive characters. Official History and Geography books are
scans, so their pages are rendered and OCRed with Arabic and English Tesseract
models before they are assembled into course PDFs.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader, PdfWriter


EXPECTED_SOURCE_PAGE_COUNTS = {
    "english_exam": 9,
    "english_activity": 112,
    "english_student": 128,
    "geography_official": 176,
    "history_official": 123,
    "social_models": 58,
    "social_models_short": 15,
    "history_notes": 57,
    "geography_notes": 66,
}

ENGLISH_UNITS = [
    ("Life Choices", (8, 16), (2, 8), "Careers, life decisions, advice, and tense revision."),
    ("Success", (17, 25), (9, 15), "Goals, achievement, experience writing, and success idioms."),
    ("Medicine", (26, 36), (16, 25), "Medicine, healthcare in Syria, and the passive voice."),
    ("Engineering", (37, 51), (26, 35), "Engineering history, engineering roles, and causative structures."),
    ("Civil Rights", (52, 58), (36, 43), "Rights, duties, law vocabulary, and relative clauses."),
    ("United Nations", (59, 65), (44, 51), "The United Nations, school rights and duties, and future forms."),
    ("Microorganisms", (66, 73), (52, 58), "Viruses, bacteria, environmental health, and conditionals."),
    ("Facts about the Human Body", (74, 87), (59, 67), "Body systems, wishes, and asking for help."),
    ("Citizenship", (88, 96), (68, 73), "Citizenship, paired conjunctions, and offers."),
    ("Culture Shock", (97, 107), (74, 81), "Cultural adaptation, email writing, and modal verbs."),
    ("Artificial Intelligence", (108, 115), (82, 89), "Uses of AI, technology vocabulary, and reported speech."),
    ("Digital Literacy", (116, 128), (90, 112), "E-government, online learning, inversion, and permission."),
]

SOCIAL_UNITS = [
    (
        "History",
        "\u0633\u0648\u0631\u064a\u0629 \u0645\u0646\u0630 \u0627\u0644\u062d\u0631\u0628 "
        "\u0627\u0644\u0639\u0627\u0644\u0645\u064a\u0629 \u0627\u0644\u0623\u0648\u0644\u0649 "
        "\u062d\u062a\u0649 \u0627\u0644\u0648\u0642\u062a \u0627\u0644\u062d\u0627\u0636\u0631",
        "Syria from the First World War to the present.",
        "history_official",
        (11, 36),
        "history_notes",
        (4, 16),
        "History-Syria",
    ),
    (
        "History",
        "\u0644\u0628\u0646\u0627\u0646 \u0648\u0627\u0644\u0623\u0631\u062f\u0646 "
        "\u0648\u0641\u0644\u0633\u0637\u064a\u0646 \u0645\u0646\u0630 \u0627\u0644\u062d\u0631\u0628 "
        "\u0627\u0644\u0639\u0627\u0644\u0645\u064a\u0629 \u0627\u0644\u0623\u0648\u0644\u0649 "
        "\u062d\u062a\u0649 \u0627\u0644\u0648\u0642\u062a \u0627\u0644\u062d\u0627\u0636\u0631",
        "Lebanon, Jordan, and Palestine from the First World War to the present.",
        "history_official",
        (37, 60),
        "history_notes",
        (17, 28),
        "History-Levant",
    ),
    (
        "History",
        "\u0627\u0644\u0639\u0631\u0627\u0642 \u0648\u0634\u0628\u0647 \u0627\u0644\u062c\u0632\u064a\u0631\u0629 "
        "\u0627\u0644\u0639\u0631\u0628\u064a\u0629 \u0645\u0646\u0630 \u0627\u0644\u062d\u0631\u0628 "
        "\u0627\u0644\u0639\u0627\u0644\u0645\u064a\u0629 \u0627\u0644\u0623\u0648\u0644\u0649 "
        "\u062d\u062a\u0649 \u0627\u0644\u0648\u0642\u062a \u0627\u0644\u062d\u0627\u0636\u0631",
        "Iraq and the Arabian Peninsula in modern history.",
        "history_official",
        (61, 84),
        "history_notes",
        (29, 37),
        "History-Iraq-Arabian-Peninsula",
    ),
    (
        "History",
        "\u0648\u0627\u062f\u064a \u0627\u0644\u0646\u064a\u0644 \u0648\u0627\u0644\u0642\u0631\u0646 "
        "\u0627\u0644\u0625\u0641\u0631\u064a\u0642\u064a \u0645\u0646\u0630 \u0627\u0644\u062d\u0631\u0628 "
        "\u0627\u0644\u0639\u0627\u0644\u0645\u064a\u0629 \u0627\u0644\u0623\u0648\u0644\u0649 "
        "\u062d\u062a\u0649 \u0627\u0644\u0648\u0642\u062a \u0627\u0644\u062d\u0627\u0636\u0631",
        "The Nile Valley and Horn of Africa in modern history.",
        "history_official",
        (85, 102),
        "history_notes",
        (38, 45),
        "History-Nile-Horn-of-Africa",
    ),
    (
        "History",
        "\u062f\u0648\u0644 \u0627\u062a\u062d\u0627\u062f \u0627\u0644\u0645\u063a\u0631\u0628 "
        "\u0627\u0644\u0639\u0631\u0628\u064a \u0645\u0646\u0630 \u0627\u0644\u062d\u0631\u0628 "
        "\u0627\u0644\u0639\u0627\u0644\u0645\u064a\u0629 \u0627\u0644\u0623\u0648\u0644\u0649 "
        "\u062d\u062a\u0649 \u0627\u0644\u0648\u0642\u062a \u0627\u0644\u062d\u0627\u0636\u0631",
        "The Arab Maghreb states in modern history.",
        "history_official",
        (103, 123),
        "history_notes",
        (46, 57),
        "History-Arab-Maghreb",
    ),
    (
        "Geography",
        "\u0627\u0644\u0648\u0637\u0646 \u0627\u0644\u0639\u0631\u0628\u064a: \u0645\u0648\u0642\u0639\u0647 "
        "\u0648\u0623\u0642\u0627\u0644\u064a\u0645\u0647 \u0648\u0645\u0643\u0627\u0646\u0629 "
        "\u0633\u0648\u0631\u064a\u0629 \u0641\u064a\u0647",
        "The Arab world, its regions, and Syria's geographical importance.",
        "geography_official",
        (8, 32),
        "geography_notes",
        (5, 12),
        "Geography-Arab-World-and-Syria",
    ),
    (
        "Geography",
        "\u0627\u0644\u0645\u0648\u0627\u0631\u062f \u0627\u0644\u0637\u0628\u064a\u0639\u064a\u0629 "
        "\u0648\u0627\u0644\u0628\u064a\u0626\u0627\u062a \u0641\u064a \u0627\u0644\u0648\u0637\u0646 "
        "\u0627\u0644\u0639\u0631\u0628\u064a \u0648\u0633\u0648\u0631\u064a\u0629",
        "Natural resources and environments in the Arab world and Syria.",
        "geography_official",
        (33, 86),
        "geography_notes",
        (13, 35),
        "Geography-Natural-Resources",
    ),
    (
        "Geography",
        "\u0627\u0644\u0645\u0648\u0627\u0631\u062f \u0627\u0644\u0628\u0634\u0631\u064a\u0629 "
        "\u0641\u064a \u0627\u0644\u0648\u0637\u0646 \u0627\u0644\u0639\u0631\u0628\u064a "
        "\u0648\u0633\u0648\u0631\u064a\u0629",
        "Human resources and patterns of living in the Arab world and Syria.",
        "geography_official",
        (87, 109),
        "geography_notes",
        (36, 43),
        "Geography-Human-Resources",
    ),
    (
        "Geography",
        "\u0627\u0644\u0623\u0646\u0634\u0637\u0629 \u0627\u0644\u0627\u0642\u062a\u0635\u0627\u062f\u064a\u0629 "
        "\u0627\u0644\u0623\u0648\u0644\u064a\u0629 \u0641\u064a \u0627\u0644\u0648\u0637\u0646 "
        "\u0627\u0644\u0639\u0631\u0628\u064a \u0648\u0633\u0648\u0631\u064a\u0629",
        "Agriculture, energy, minerals, and other primary economic activities.",
        "geography_official",
        (110, 145),
        "geography_notes",
        (44, 55),
        "Geography-Primary-Economic-Activities",
    ),
    (
        "Geography",
        "\u0627\u0644\u0623\u0646\u0634\u0637\u0629 \u0627\u0644\u0627\u0642\u062a\u0635\u0627\u062f\u064a\u0629 "
        "\u0627\u0644\u062b\u0627\u0646\u0648\u064a\u0629 \u0648\u0627\u0644\u062b\u0627\u0644\u062b\u064a\u0629 "
        "\u0641\u064a \u0627\u0644\u0648\u0637\u0646 \u0627\u0644\u0639\u0631\u0628\u064a "
        "\u0648\u0633\u0648\u0631\u064a\u0629",
        "Industry, transport, trade, tourism, and service activities.",
        "geography_official",
        (146, 176),
        "geography_notes",
        (56, 66),
        "Geography-Secondary-Tertiary-Activities",
    ),
]


@dataclass(frozen=True)
class BuildPaths:
    output_dir: Path
    cache_dir: Path
    pdftoppm: Path
    tesseract: Path
    tessdata: Path


def discover_sources(source_dir: Path) -> dict[str, Path]:
    by_count: dict[int, list[Path]] = {}
    for path in source_dir.glob("*.pdf"):
        page_count = len(PdfReader(path).pages)
        by_count.setdefault(page_count, []).append(path)

    sources = {}
    for key, page_count in EXPECTED_SOURCE_PAGE_COUNTS.items():
        matches = by_count.get(page_count, [])
        if len(matches) != 1:
            raise RuntimeError(
                f"Expected one {page_count}-page PDF for {key}, found {len(matches)}."
            )
        sources[key] = matches[0]
    return sources


def add_metadata(writer: PdfWriter, title: str, source_range: tuple[int, int]) -> None:
    writer.add_metadata(
        {
            "/Title": title,
            "/Subject": f"Course-scoped source pages {source_range[0]}-{source_range[1]}",
            "/Producer": "EduMind curriculum resource builder",
        }
    )


def split_pdf(
    source: Path,
    page_range: tuple[int, int],
    destination: Path,
    title: str,
) -> None:
    expected_pages = page_range[1] - page_range[0] + 1
    if destination.exists() and len(PdfReader(destination).pages) == expected_pages:
        return
    reader = PdfReader(source)
    writer = PdfWriter()
    for page_number in range(page_range[0], page_range[1] + 1):
        writer.add_page(reader.pages[page_number - 1])
    add_metadata(writer, title, page_range)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as output_file:
        writer.write(output_file)


def prepare_ocr_source(source: Path, alias: str, cache_dir: Path) -> Path:
    """Give Poppler an ASCII-only path on Windows."""
    alias_dir = cache_dir / "_source_aliases"
    alias_dir.mkdir(parents=True, exist_ok=True)
    destination = alias_dir / f"{alias}.pdf"
    if not destination.exists() or destination.stat().st_size != source.stat().st_size:
        shutil.copy2(source, destination)
    return destination


def render_and_ocr_page(
    source: Path,
    page_number: int,
    cache_root: Path,
    paths: BuildPaths,
) -> Path:
    book_cache = cache_root / source.stem
    book_cache.mkdir(parents=True, exist_ok=True)
    page_pdf = book_cache / f"{page_number:04d}.pdf"
    if page_pdf.exists() and len(PdfReader(page_pdf).pages) == 1:
        return page_pdf

    image_prefix = book_cache / f"{page_number:04d}"
    page_image = image_prefix.with_suffix(".jpg")
    render_result = subprocess.run(
        [
            str(paths.pdftoppm),
            "-f",
            str(page_number),
            "-l",
            str(page_number),
            "-r",
            "220",
            "-jpeg",
            "-jpegopt",
            "quality=88,optimize=y",
            "-singlefile",
            str(source),
            str(image_prefix),
        ],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    if render_result.returncode:
        raise RuntimeError(
            f"Poppler failed on {source.name} page {page_number}: "
            f"{render_result.stderr.strip()}"
        )
    subprocess.run(
        [
            str(paths.tesseract),
            str(page_image),
            str(image_prefix),
            "-l",
            "ara+eng",
            "--tessdata-dir",
            str(paths.tessdata),
            "--oem",
            "1",
            "--psm",
            "3",
            "--dpi",
            "220",
            "pdf",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    page_image.unlink(missing_ok=True)
    if not page_pdf.exists():
        raise RuntimeError(f"OCR did not create {page_pdf}.")
    return page_pdf


def ensure_ocr_pages(
    source: Path,
    page_numbers: list[int],
    paths: BuildPaths,
    workers: int,
) -> dict[int, Path]:
    page_map = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        future_map = {
            executor.submit(
                render_and_ocr_page,
                source,
                page_number,
                paths.cache_dir,
                paths,
            ): page_number
            for page_number in page_numbers
        }
        completed = 0
        total = len(future_map)
        for future in concurrent.futures.as_completed(future_map):
            page_number = future_map[future]
            page_map[page_number] = future.result()
            completed += 1
            if completed == 1 or completed % 10 == 0 or completed == total:
                print(f"OCR {source.name}: {completed}/{total} pages", flush=True)
    return page_map


def assemble_ocr_pdf(
    page_map: dict[int, Path],
    page_range: tuple[int, int],
    destination: Path,
    title: str,
) -> None:
    expected_pages = page_range[1] - page_range[0] + 1
    if destination.exists():
        existing_reader = PdfReader(destination)
        existing_text = "".join(
            page.extract_text() or "" for page in existing_reader.pages
        )
        if (
            len(existing_reader.pages) == expected_pages
            and len(existing_text.strip()) >= expected_pages * 80
        ):
            return
    writer = PdfWriter()
    for page_number in range(page_range[0], page_range[1] + 1):
        writer.add_page(PdfReader(page_map[page_number]).pages[0])
    add_metadata(writer, title, page_range)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as output_file:
        writer.write(output_file)


def resource_entry(
    path: Path,
    source_type: str,
    unit_title: str,
    track: str,
    chapter_title: str = "",
) -> dict:
    return {
        "path": str(path.resolve()),
        "file_name": path.name,
        "source_type": source_type,
        "curriculum_country": "SY",
        "education_track": track,
        "academic_year": "2025-2026",
        "edition": "Syrian national curriculum 2025-2026",
        "unit_title": unit_title,
        "chapter_title": chapter_title,
    }


def build_all(sources: dict[str, Path], paths: BuildPaths, workers: int) -> dict:
    paths.output_dir.mkdir(parents=True, exist_ok=True)
    english_dir = paths.output_dir / "english-baccalaureate"
    social_dir = paths.output_dir / "grade-9-social-studies"
    english_courses = []
    social_courses = []

    for index, (title, student_range, activity_range, description) in enumerate(
        ENGLISH_UNITS,
        start=1,
    ):
        slug = "-".join(title.replace("'", "").split())
        student_output = english_dir / f"EN-{index:02d}-{slug}-Student-Book.pdf"
        activity_output = english_dir / f"EN-{index:02d}-{slug}-Activity-Book.pdf"
        split_pdf(sources["english_student"], student_range, student_output, title)
        split_pdf(sources["english_activity"], activity_range, activity_output, title)
        english_courses.append(
            {
                "title": title,
                "description": description,
                "order_index": index,
                "status": "active",
                "resources": [
                    resource_entry(student_output, "official_textbook", title, "scientific", "Student Book"),
                    resource_entry(activity_output, "official_textbook", title, "scientific", "Activity Book"),
                ],
            }
        )

    exam_title = "Final Exam Practice and Answer Analysis"
    english_exam_output = english_dir / "EN-13-Final-Exam-Practice-2025.pdf"
    english_exam_source = prepare_ocr_source(
        sources["english_exam"],
        "english-exam-2025",
        paths.cache_dir,
    )
    english_exam_pages = ensure_ocr_pages(
        english_exam_source,
        list(range(1, 10)),
        paths,
        workers,
    )
    assemble_ocr_pdf(
        english_exam_pages,
        (1, 9),
        english_exam_output,
        exam_title,
    )
    english_courses.append(
        {
            "title": exam_title,
            "description": "Practice with the 2025 examination and its marking scheme.",
            "order_index": 13,
            "status": "active",
            "resources": [
                resource_entry(english_exam_output, "worksheet", exam_title, "scientific")
            ],
        }
    )

    history_pages = list(range(11, 124))
    geography_pages = list(range(8, 177))
    history_ocr_source = prepare_ocr_source(
        sources["history_official"],
        "history-official",
        paths.cache_dir,
    )
    geography_ocr_source = prepare_ocr_source(
        sources["geography_official"],
        "geography-official",
        paths.cache_dir,
    )
    history_ocr_pages = ensure_ocr_pages(
        history_ocr_source,
        history_pages,
        paths,
        workers,
    )
    geography_ocr_pages = ensure_ocr_pages(
        geography_ocr_source,
        geography_pages,
        paths,
        workers,
    )

    for index, (
        strand,
        title,
        description,
        official_key,
        official_range,
        notes_key,
        notes_range,
        slug,
    ) in enumerate(SOCIAL_UNITS, start=1):
        official_output = social_dir / f"SOC-{index:02d}-{slug}-Official-OCR.pdf"
        notes_output = social_dir / f"SOC-{index:02d}-{slug}-Notes.pdf"
        page_map = history_ocr_pages if strand == "History" else geography_ocr_pages
        assemble_ocr_pdf(page_map, official_range, official_output, title)
        split_pdf(sources[notes_key], notes_range, notes_output, title)
        social_courses.append(
            {
                "title": title,
                "description": f"{strand}: {description}",
                "order_index": index,
                "status": "active",
                "resources": [
                    resource_entry(
                        official_output,
                        "official_textbook",
                        title,
                        "general",
                        strand,
                    ),
                    resource_entry(
                        notes_output,
                        "teacher_notes",
                        title,
                        "general",
                        strand,
                    ),
                ],
            }
        )

    review_title = (
        "\u0627\u0644\u0645\u0631\u0627\u062c\u0639\u0629 \u0627\u0644\u0634\u0627\u0645\u0644\u0629 "
        "\u0648\u0646\u0645\u0627\u0630\u062c \u0627\u0644\u0627\u0645\u062a\u062d\u0627\u0646"
    )
    model_output = social_dir / "SOC-11-Comprehensive-Exam-Models.pdf"
    short_model_output = social_dir / "SOC-11-Additional-Comprehensive-Models.pdf"
    split_pdf(sources["social_models"], (1, 58), model_output, review_title)
    split_pdf(sources["social_models_short"], (1, 15), short_model_output, review_title)
    social_courses.append(
        {
            "title": review_title,
            "description": "Cumulative Social Studies practice and comprehensive examination models.",
            "order_index": 11,
            "status": "active",
            "resources": [
                resource_entry(model_output, "worksheet", review_title, "general"),
                resource_entry(short_model_output, "worksheet", review_title, "general"),
            ],
        }
    )

    manifest = {
        "subjects": [
            {
                "name": "English - Scientific Baccalaureate",
                "description": "Syrian Scientific Baccalaureate English curriculum for 2025-2026.",
                "grade_level": 12,
                "courses": english_courses,
            },
            {
                "name": "Social Studies - Grade 9",
                "description": "Syrian Grade 9 History and Geography curriculum for 2025-2026.",
                "grade_level": 9,
                "courses": social_courses,
            },
        ]
    }
    manifest_path = paths.output_dir / "curriculum-manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return manifest


def validate_manifest(manifest: dict) -> None:
    failures = []
    resource_count = 0
    for subject in manifest["subjects"]:
        for course in subject["courses"]:
            for resource in course["resources"]:
                resource_count += 1
                path = Path(resource["path"])
                if not path.exists():
                    failures.append(f"Missing: {path}")
                    continue
                reader = PdfReader(path)
                if not reader.pages:
                    failures.append(f"No pages: {path}")
                    continue
                text = "".join((page.extract_text() or "") for page in reader.pages)
                minimum_chars = max(40, len(reader.pages) * 80)
                if len(text.strip()) < minimum_chars:
                    failures.append(f"Insufficient searchable text: {path}")
    if failures:
        raise RuntimeError("\n".join(failures))
    print(f"Validated {resource_count} searchable course PDF resources.", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--cache-dir", type=Path, required=True)
    parser.add_argument("--pdftoppm", type=Path, required=True)
    parser.add_argument("--tesseract", type=Path, required=True)
    parser.add_argument("--tessdata", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=max(1, min(3, os.cpu_count() or 1)))
    args = parser.parse_args()

    paths = BuildPaths(
        output_dir=args.output_dir.resolve(),
        cache_dir=args.cache_dir.resolve(),
        pdftoppm=args.pdftoppm.resolve(),
        tesseract=args.tesseract.resolve(),
        tessdata=args.tessdata.resolve(),
    )
    for required_path in (paths.pdftoppm, paths.tesseract, paths.tessdata):
        if not required_path.exists():
            raise FileNotFoundError(required_path)
    sources = discover_sources(args.source_dir.resolve())
    print("Discovered all nine source PDFs.", flush=True)
    manifest = build_all(sources, paths, max(1, args.workers))
    validate_manifest(manifest)


if __name__ == "__main__":
    main()
