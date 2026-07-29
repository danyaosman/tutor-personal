from django.contrib.auth import get_user_model
from django.test import TestCase

from ai_tutor.models import ResourceChunk
from ai_tutor.services.resource_sampling import sample_course_chunks
from courses.models import Course, CourseResource, Subject


class ResourceSamplingTests(TestCase):
    def setUp(self):
        teacher = get_user_model().objects.create_user(
            username="sampling-teacher",
            password="test-password",
            role="teacher",
        )
        subject = Subject.objects.create(
            teacher=teacher,
            name="Science",
            description="",
            grade_level=8,
        )
        self.course = Course.objects.create(
            teacher=teacher,
            subject=subject,
            title="Biology",
            description="",
            status="active",
        )
        self.resources = [
            CourseResource.objects.create(
                course=self.course,
                file_name=f"book-{resource_number}.txt",
                file=f"course_resources/book-{resource_number}.txt",
                file_size=100,
                processing_status="completed",
            )
            for resource_number in range(2)
        ]
        for resource in self.resources:
            ResourceChunk.objects.bulk_create(
                [
                    ResourceChunk(
                        resource=resource,
                        chunk_index=index,
                        content=f"Resource {resource.id}, section {index}",
                        page_number=index + 1,
                    )
                    for index in range(20)
                ]
            )

    def test_sampling_balances_resources_and_spreads_across_book(self):
        chunks = sample_course_chunks(self.course, limit=8, seed=0)

        self.assertEqual(len(chunks), 8)
        self.assertEqual(
            [chunk.resource_id for chunk in chunks],
            [self.resources[0].id, self.resources[1].id] * 4,
        )
        self.assertGreater(max(chunk.chunk_index for chunk in chunks), 10)

    def test_later_generation_rotates_to_different_sections(self):
        first = {
            (chunk.resource_id, chunk.chunk_index)
            for chunk in sample_course_chunks(self.course, limit=8, seed=0)
        }
        second = {
            (chunk.resource_id, chunk.chunk_index)
            for chunk in sample_course_chunks(self.course, limit=8, seed=1)
        }

        self.assertNotEqual(first, second)
