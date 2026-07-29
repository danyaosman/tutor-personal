from django.contrib.auth import get_user_model
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from ai_tutor.models import ResourceChunk

from .models import Course, CourseResource, Subject, Syllabus, SyllabusRevision


User = get_user_model()


@override_settings(AI_API_KEY="")
class SubjectSyllabusAPITests(APITestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username="subject-syllabus-teacher",
            password="StrongPassword123!",
            role=User.TEACHER,
        )
        self.subject = Subject.objects.create(
            teacher=self.teacher,
            name="Biology",
            description="Biology from cells to ecosystems.",
            grade_level=10,
        )
        self.first_course = Course.objects.create(
            teacher=self.teacher,
            subject=self.subject,
            title="Cell Biology",
            description="Start with cells.",
            status="active",
            order_index=0,
        )
        self.second_course = Course.objects.create(
            teacher=self.teacher,
            subject=self.subject,
            title="Ecology",
            description="Build toward ecosystems.",
            status="active",
            order_index=1,
        )
        for course, file_name, content in (
            (self.first_course, "cells.txt", "Cells are the basic units of life."),
            (self.second_course, "ecology.txt", "Ecosystems connect organisms and environments."),
        ):
            resource = CourseResource.objects.create(
                course=course,
                file_name=file_name,
                file=f"course_resources/{file_name}",
                file_size=100,
                processing_status="completed",
            )
            ResourceChunk.objects.create(
                resource=resource,
                chunk_index=0,
                page_number=1,
                content=content,
            )

    def test_teacher_generates_and_edits_one_subject_syllabus(self):
        self.client.force_authenticate(user=self.teacher)
        detail_url = reverse(
            "subject-syllabus",
            kwargs={"subject_pk": self.subject.id},
        )
        generate_url = reverse(
            "subject-syllabus-generate",
            kwargs={"subject_pk": self.subject.id},
        )

        generated = self.client.post(
            generate_url,
            {
                "notes": "Emphasize how each course builds on the previous one.",
                "language": "en",
            },
            format="json",
        )
        edited = self.client.patch(
            detail_url,
            {"edited_content": "Teacher-edited subject plan"},
            format="json",
        )

        self.assertEqual(generated.status_code, status.HTTP_200_OK)
        self.assertEqual(generated.data["subject_id"], self.subject.id)
        self.assertIn("Cell Biology", generated.data["generated_content"])
        self.assertIn("Ecology", generated.data["generated_content"])
        self.assertIn("cells.txt", generated.data["generated_content"])
        self.assertIn("ecology.txt", generated.data["generated_content"])
        self.assertEqual(edited.status_code, status.HTTP_200_OK)
        self.assertEqual(edited.data["content"], "Teacher-edited subject plan")
        self.assertEqual(
            Syllabus.objects.get(subject=self.subject).edited_content,
            "Teacher-edited subject plan",
        )

    def test_regeneration_requires_confirmation_and_keeps_revision(self):
        self.client.force_authenticate(user=self.teacher)
        detail_url = reverse("subject-syllabus", kwargs={"subject_pk": self.subject.id})
        generate_url = reverse(
            "subject-syllabus-generate",
            kwargs={"subject_pk": self.subject.id},
        )
        self.client.post(generate_url, {"language": "en"}, format="json")
        self.client.patch(
            detail_url,
            {"edited_content": "Do not overwrite this silently"},
            format="json",
        )

        blocked = self.client.post(generate_url, {"language": "en"}, format="json")
        confirmed = self.client.post(
            generate_url,
            {"language": "en", "overwrite": True},
            format="json",
        )

        self.assertEqual(blocked.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(
            blocked.data["code"],
            "syllabus_overwrite_confirmation_required",
        )
        self.assertEqual(confirmed.status_code, status.HTTP_200_OK)
        self.assertEqual(SyllabusRevision.objects.count(), 1)
        self.assertEqual(
            SyllabusRevision.objects.get().edited_content,
            "Do not overwrite this silently",
        )
