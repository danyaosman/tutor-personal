from django.db import models
from accounts.models import User


class Subject(models.Model):
    GRADE_CHOICES = [(i, f"Grade {i}") for i in range(1, 13)]

    teacher = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="subjects"
    )

    name = models.CharField(max_length=255)

    description = models.TextField()

    grade_level = models.PositiveIntegerField(
        choices = GRADE_CHOICES
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )
    updated_at = models.DateTimeField(
        auto_now=True
    )
    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["teacher", "name", "grade_level"],
                name="unique_subject_name_grade_per_teacher"
            )
        ]

    def __str__(self):
        return self.name


class SubjectEnrollment(models.Model):

    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="subject_enrollments"
    )

    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name="enrollments"
    )

    enrolled_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["student", "subject"],
                name="unique_subject_enrollment"
            )
        ]

    def __str__(self):
        return f"{self.student} -> {self.subject}"



class Course(models.Model):

    teacher = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="courses"
    )

    title = models.CharField(max_length=255)

    description = models.TextField()

    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name='courses'
        )

    status = models.CharField(max_length=30)

    order_index = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )



class Classroom(models.Model):

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="classrooms"
    )

    name = models.CharField(max_length=255)

    description = models.TextField(
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

class ClassroomEnrollment(models.Model):

    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="classroom_enrollments"
    )

    classroom = models.ForeignKey(
        Classroom,
        on_delete=models.CASCADE,
        related_name="enrollments"
    )

    enrolled_at = models.DateTimeField(
        auto_now_add=True
    )


class CourseResource(models.Model):

    STATUS_CHOICES = [
        ("uploaded","Uploaded"),
        ("processing","Processing"),
        ("completed","Completed"),
        ("failed","Failed"),
    ]
    SOURCE_TYPE_CHOICES = [
        ("official_textbook", "Official textbook"),
        ("teacher_notes", "Teacher notes"),
        ("worksheet", "Worksheet"),
        ("supplementary", "Supplementary material"),
    ]
    EDUCATION_TRACK_CHOICES = [
        ("", "Not specified"),
        ("general", "General"),
        ("scientific", "Scientific"),
        ("literary", "Literary"),
        ("vocational", "Vocational"),
        ("other", "Other"),
    ]

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="resources"
    )

    file_name = models.CharField(max_length=255)

    file = models.FileField(
        upload_to="course_resources/"
    )

    file_size = models.IntegerField()

    is_style_example = models.BooleanField(
        default=False
    )

    source_type = models.CharField(
        max_length=30,
        choices=SOURCE_TYPE_CHOICES,
        default="supplementary",
    )

    curriculum_country = models.CharField(
        max_length=2,
        default="SY",
    )

    education_track = models.CharField(
        max_length=20,
        choices=EDUCATION_TRACK_CHOICES,
        blank=True,
        default="",
    )

    academic_year = models.CharField(max_length=20, blank=True, default="")

    edition = models.CharField(max_length=100, blank=True, default="")

    unit_title = models.CharField(max_length=255, blank=True, default="")

    chapter_title = models.CharField(max_length=255, blank=True, default="")

    processing_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="uploaded"
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )


class ResourceProcessingJob(models.Model):
    STATUS_CHOICES = [
        ("queued", "Queued"),
        ("processing", "Processing"),
        ("completed", "Completed"),
        ("failed", "Failed"),
    ]

    resource = models.OneToOneField(
        CourseResource,
        on_delete=models.CASCADE,
        related_name="processing_job",
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="resource_processing_jobs",
    )
    teacher = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="resource_processing_jobs",
    )
    file_name = models.CharField(max_length=255)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="queued",
    )
    progress_percent = models.PositiveSmallIntegerField(default=0)
    current_step = models.CharField(max_length=120, default="Waiting for worker")
    error_message = models.TextField(blank=True)
    attempt_count = models.PositiveIntegerField(default=0)
    queued_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)



class Syllabus(models.Model):

    subject = models.OneToOneField(
        Subject,
        on_delete=models.CASCADE,
        related_name="syllabus"
    )

    generated_content = models.TextField()

    edited_content = models.TextField(
        blank=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )


class SyllabusRevision(models.Model):
    syllabus = models.ForeignKey(
        Syllabus,
        on_delete=models.CASCADE,
        related_name="revisions",
    )
    generated_content = models.TextField(blank=True)
    edited_content = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
