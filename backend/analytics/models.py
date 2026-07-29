from django.db import models
from accounts.models import User
from courses.models import Course

class WeaknessReport(models.Model):

    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE
    )

    weakness_summary = models.TextField()

    weak_topics = models.JSONField()

    generated_at = models.DateTimeField(
        auto_now_add=True
    )

class TeachingStyleExample(models.Model):

    teacher = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )

    course = models.ForeignKey(
        Course,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    example_text = models.TextField()

    source_file_url = models.URLField()


class TeachingStyleResource(models.Model):
    STATUS_CHOICES = [
        ("uploaded", "Uploaded"),
        ("processing", "Processing"),
        ("completed", "Completed"),
        ("failed", "Failed"),
    ]

    teacher = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="teaching_style_resources",
    )
    file_name = models.CharField(max_length=255)
    file = models.FileField(upload_to="teaching_style_resources/")
    file_size = models.IntegerField()
    extracted_text = models.TextField(blank=True)
    processing_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="uploaded",
    )
    created_at = models.DateTimeField(auto_now_add=True)
