import os
import tempfile
from types import SimpleNamespace

from django.test import SimpleTestCase
from rest_framework import serializers

from ai_tutor.services.pdf_service import extract_resource_pages
from analytics.serializers import TeachingStyleResourceSerializer
from courses.serializers import CourseResourceSerializer


def upload_stub(name, size, sample):
    return SimpleNamespace(
        name=name,
        size=size,
        tell=lambda: 0,
        read=lambda _size: sample,
        seek=lambda _position: None,
    )


class ResourceUploadTests(SimpleTestCase):
    def test_txt_resource_is_extracted(self):
        handle, path = tempfile.mkstemp(suffix=".txt")
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as text_file:
                text_file.write("مرحباً بكم في درس العلوم.\nThis is a course note.")

            pages = extract_resource_pages(path)

            self.assertEqual(len(pages), 1)
            self.assertIn("درس العلوم", pages[0].content)
            self.assertIn("course note", pages[0].content)
        finally:
            if os.path.exists(path):
                os.remove(path)

    def test_course_resources_accept_pdf_and_txt_up_to_200_mb(self):
        serializer = CourseResourceSerializer()
        serializer.validate_file(
            upload_stub("book.pdf", 200 * 1024 * 1024, b"%PDF-1.7")
        )
        serializer.validate_file(
            upload_stub("notes.txt", 200 * 1024 * 1024, b"Readable notes")
        )
        with self.assertRaises(serializers.ValidationError):
            serializer.validate_file(
                upload_stub(
                    "oversized.pdf",
                    200 * 1024 * 1024 + 1,
                    b"%PDF-1.7",
                )
            )

    def test_digital_twin_resources_are_limited_to_50_mb(self):
        serializer = TeachingStyleResourceSerializer()
        serializer.validate_file(
            upload_stub("style.txt", 50 * 1024 * 1024, b"Teaching example")
        )
        with self.assertRaises(serializers.ValidationError):
            serializer.validate_file(
                upload_stub(
                    "oversized.txt",
                    50 * 1024 * 1024 + 1,
                    b"Teaching example",
                )
            )

    def test_pdf_extension_cannot_hide_an_invalid_file(self):
        serializer = CourseResourceSerializer()

        with self.assertRaisesMessage(serializers.ValidationError, "valid PDF"):
            serializer.validate_file(
                upload_stub("not-really-a-pdf.pdf", 20, b"plain text")
            )

    def test_binary_file_cannot_be_uploaded_as_txt(self):
        serializer = CourseResourceSerializer()

        with self.assertRaisesMessage(serializers.ValidationError, "readable TXT"):
            serializer.validate_file(
                upload_stub("binary.txt", 20, b"hello\x00world")
            )
