import json
import time
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from ai_tutor.services.arabic_normalization import normalize_for_retrieval
from ai_tutor.services.retrieval_service import RetrievalService
from courses.models import Course


DEFAULT_DATASET = (
    Path(__file__).resolve().parents[2]
    / "evaluation"
    / "syrian_science_starter.json"
)


class Command(BaseCommand):
    help = "Evaluate course retrieval against the Arabic Syrian-curriculum starter set."

    def add_arguments(self, parser):
        parser.add_argument("--course-id", type=int, required=True)
        parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
        parser.add_argument("--output", type=Path)
        parser.add_argument("--limit", type=int, default=4)

    def handle(self, *args, **options):
        try:
            course = Course.objects.select_related("subject").get(
                pk=options["course_id"]
            )
        except Course.DoesNotExist as exc:
            raise CommandError("The selected course does not exist.") from exc

        dataset_path = options["dataset"]
        try:
            dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise CommandError(f"Could not read dataset: {exc}") from exc

        results = []
        for item in dataset.get("questions", []):
            started = time.perf_counter()
            chunks = RetrievalService.retrieve_chunks(
                course,
                item["question"],
                limit=options["limit"],
            )
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            context = normalize_for_retrieval(
                " ".join(chunk.content for chunk in chunks)
            )
            expected_terms = [
                normalize_for_retrieval(term)
                for term in item.get("expected_terms", [])
            ]
            matched_terms = [term for term in expected_terms if term in context]
            term_recall = (
                len(matched_terms) / len(expected_terms)
                if expected_terms
                else None
            )
            expected_pages = set(item.get("expected_pages", []))
            returned_pages = {
                chunk.page_number
                for chunk in chunks
                if chunk.page_number is not None
            }
            answerable = item.get("answerable", True)
            results.append(
                {
                    "id": item["id"],
                    "question": item["question"],
                    "answerable": answerable,
                    "retrieved_chunks": len(chunks),
                    "abstention_correct": (not chunks) if not answerable else None,
                    "term_recall": term_recall,
                    "matched_terms": matched_terms,
                    "page_hit": (
                        bool(expected_pages & returned_pages)
                        if expected_pages
                        else None
                    ),
                    "sources": [
                        {
                            "resource": chunk.resource.file_name,
                            "source_type": chunk.resource.source_type,
                            "page": chunk.page_number,
                            "distance": round(float(chunk.distance), 4),
                        }
                        for chunk in chunks
                    ],
                    "latency_ms": elapsed_ms,
                }
            )

        answerable_results = [result for result in results if result["answerable"]]
        abstention_results = [result for result in results if not result["answerable"]]
        recalls = [
            result["term_recall"]
            for result in answerable_results
            if result["term_recall"] is not None
        ]
        report = {
            "dataset": dataset.get("name", dataset_path.name),
            "course": {
                "id": course.id,
                "title": course.title,
                "subject": course.subject.name,
                "grade_level": course.subject.grade_level,
            },
            "summary": {
                "questions": len(results),
                "retrieval_rate": self._average(
                    [bool(result["retrieved_chunks"]) for result in answerable_results]
                ),
                "mean_expected_term_recall": self._average(recalls),
                "abstention_accuracy": self._average(
                    [result["abstention_correct"] for result in abstention_results]
                ),
                "mean_latency_ms": self._average(
                    [result["latency_ms"] for result in results]
                ),
            },
            "results": results,
        }
        rendered = json.dumps(report, ensure_ascii=False, indent=2)
        if options["output"]:
            options["output"].parent.mkdir(parents=True, exist_ok=True)
            options["output"].write_text(rendered, encoding="utf-8")
            self.stdout.write(self.style.SUCCESS(f"Report saved to {options['output']}"))
        else:
            self.stdout.write(rendered)

    @staticmethod
    def _average(values):
        return round(sum(values) / len(values), 4) if values else None
