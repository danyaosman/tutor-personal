import shutil
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from ai_tutor.models import ResourceChunk
from ai_tutor.services.chunk_service import TransientResourceProcessingError
from ai_tutor.services.pdf_service import PDFPageText
from ai_tutor.tasks import process_resource_job
from courses.models import (
    Course,
    CourseResource,
    ResourceProcessingJob,
    Subject,
)


User = get_user_model()


class ResourceQueueTests(APITestCase):
    def setUp(self):
        self.media_root = tempfile.mkdtemp()
        self.media_override = override_settings(MEDIA_ROOT=self.media_root)
        self.media_override.enable()
        self.addCleanup(self.media_override.disable)
        self.addCleanup(shutil.rmtree, self.media_root, True)
        self.teacher = User.objects.create_user(
            username="queue-teacher",
            password="StrongPassword123!",
            role=User.TEACHER,
        )
        subject = Subject.objects.create(
            teacher=self.teacher,
            name="Queue Science",
            description="Queue tests",
            grade_level=10,
        )
        self.course = Course.objects.create(
            teacher=self.teacher,
            subject=subject,
            title="Queued Resources",
            description="Queue tests",
            status="active",
        )

    def create_job(self):
        uploaded_file = SimpleUploadedFile(
            "queue-notes.pdf",
            b"%PDF-1.4 queue test",
            content_type="application/pdf",
        )
        resource = CourseResource.objects.create(
            course=self.course,
            file_name=uploaded_file.name,
            file=uploaded_file,
            file_size=uploaded_file.size,
            processing_status="uploaded",
        )
        return ResourceProcessingJob.objects.create(
            resource=resource,
            course=self.course,
            teacher=self.teacher,
            file_name=resource.file_name,
        )

    @patch("ai_tutor.services.chunk_service.EmbeddingService.embed_chunks")
    @patch("ai_tutor.services.chunk_service.extract_pdf_pages")
    def test_worker_completes_job_and_persists_progress(
        self,
        extract_pdf_pages,
        embed_chunks,
    ):
        extract_pdf_pages.return_value = [
            PDFPageText(page_number=1, content="Cells are the basic unit of life."),
        ]
        embed_chunks.side_effect = lambda texts: [[0.2] * 1024 for _ in texts]
        job = self.create_job()

        process_resource_job(job.id)

        job.refresh_from_db()
        job.resource.refresh_from_db()
        self.assertEqual(job.status, "completed")
        self.assertEqual(job.progress_percent, 100)
        self.assertEqual(job.current_step, "Resource is ready")
        self.assertEqual(job.attempt_count, 1)
        self.assertEqual(job.resource.processing_status, "completed")
        self.assertEqual(ResourceChunk.objects.filter(resource=job.resource).count(), 1)

    @patch("ai_tutor.tasks.process_course_resource")
    def test_transient_failure_returns_job_to_queue_for_retry(self, process_resource):
        process_resource.side_effect = TransientResourceProcessingError(
            "Embedding service temporarily unavailable."
        )
        job = self.create_job()

        with self.assertRaises(TransientResourceProcessingError):
            process_resource_job(job.id)

        job.refresh_from_db()
        self.assertEqual(job.status, "queued")
        self.assertEqual(job.current_step, "Waiting to retry")
        self.assertEqual(job.attempt_count, 1)

    @patch("ai_tutor.tasks.process_course_resource")
    def test_completed_job_is_idempotent(self, process_resource):
        job = self.create_job()
        job.status = "completed"
        job.progress_percent = 100
        job.save(update_fields=["status", "progress_percent"])

        process_resource_job(job.id)

        process_resource.assert_not_called()
