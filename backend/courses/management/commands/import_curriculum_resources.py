import json
from pathlib import Path

from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import User
from ai_tutor.tasks import dispatch_resource_job
from courses.models import Course, CourseResource, ResourceProcessingJob, Subject


class Command(BaseCommand):
    help = "Import a generated curriculum manifest for one teacher without duplicates."

    def add_arguments(self, parser):
        parser.add_argument("--manifest", type=Path, required=True)
        parser.add_argument("--teacher", required=True)
        parser.add_argument(
            "--no-dispatch",
            action="store_true",
            help="Create queued jobs without sending them to the resource worker.",
        )

    def handle(self, *args, **options):
        manifest_path = options["manifest"].resolve()
        if not manifest_path.exists():
            raise CommandError(f"Manifest not found: {manifest_path}")
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise CommandError(f"Could not read manifest: {exc}") from exc

        teacher_identifier = options["teacher"]
        teacher = (
            User.objects.filter(username=teacher_identifier).first()
            or User.objects.filter(email__iexact=teacher_identifier).first()
        )
        if teacher is None:
            raise CommandError(f"Teacher not found: {teacher_identifier}")
        if teacher.role != "teacher":
            raise CommandError(f"User {teacher.username} is not a teacher.")

        created_subjects = 0
        created_courses = 0
        created_resources = 0
        skipped_resources = 0
        job_ids = []

        for subject_data in manifest.get("subjects", []):
            subject, subject_created = Subject.objects.get_or_create(
                teacher=teacher,
                name=subject_data["name"],
                grade_level=subject_data["grade_level"],
                defaults={"description": subject_data["description"]},
            )
            if subject_created:
                created_subjects += 1
            elif subject.description != subject_data["description"]:
                subject.description = subject_data["description"]
                subject.save(update_fields=["description", "updated_at"])

            for course_data in subject_data.get("courses", []):
                course = (
                    Course.objects.filter(
                        teacher=teacher,
                        subject=subject,
                        title=course_data["title"],
                    )
                    .order_by("id")
                    .first()
                )
                if course is None:
                    course = Course.objects.create(
                        teacher=teacher,
                        subject=subject,
                        title=course_data["title"],
                        description=course_data["description"],
                        status=course_data["status"],
                        order_index=course_data["order_index"],
                    )
                    created_courses += 1
                else:
                    changed_fields = []
                    for field in ("description", "status", "order_index"):
                        value = course_data[field]
                        if getattr(course, field) != value:
                            setattr(course, field, value)
                            changed_fields.append(field)
                    if changed_fields:
                        changed_fields.append("updated_at")
                        course.save(update_fields=changed_fields)

                for resource_data in course_data.get("resources", []):
                    source_path = Path(resource_data["path"]).resolve()
                    if not source_path.exists():
                        raise CommandError(f"Resource not found: {source_path}")
                    existing = CourseResource.objects.filter(
                        course=course,
                        file_name=resource_data["file_name"],
                    ).first()
                    if existing is not None:
                        skipped_resources += 1
                        continue

                    with transaction.atomic():
                        resource = CourseResource(
                            course=course,
                            file_name=resource_data["file_name"],
                            file_size=source_path.stat().st_size,
                            processing_status="uploaded",
                            is_style_example=False,
                            source_type=resource_data["source_type"],
                            curriculum_country=resource_data["curriculum_country"],
                            education_track=resource_data["education_track"],
                            academic_year=resource_data["academic_year"],
                            edition=resource_data["edition"],
                            unit_title=resource_data["unit_title"],
                            chapter_title=resource_data["chapter_title"],
                        )
                        with source_path.open("rb") as source_file:
                            resource.file.save(
                                resource_data["file_name"],
                                File(source_file),
                                save=False,
                            )
                            resource.save()
                        job = ResourceProcessingJob.objects.create(
                            resource=resource,
                            course=course,
                            teacher=teacher,
                            file_name=resource.file_name,
                        )
                        job_ids.append(job.id)
                        created_resources += 1

        if not options["no_dispatch"]:
            for job_id in job_ids:
                dispatch_resource_job(job_id)

        self.stdout.write(
            self.style.SUCCESS(
                "Import complete: "
                f"{created_subjects} subjects, "
                f"{created_courses} courses, "
                f"{created_resources} resources created; "
                f"{skipped_resources} existing resources skipped; "
                f"{len(job_ids)} jobs queued."
            )
        )
