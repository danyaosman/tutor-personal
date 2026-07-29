from rest_framework import serializers
from ai_tutor.services.language_service import localize_curriculum_name, normalize_language
from edu.upload_validation import validate_pdf_or_txt

from .models import (
    Course,
    CourseResource,
    ResourceProcessingJob,
    Subject,
    SubjectEnrollment,
    Syllabus,
)

VALID_GRADE_LEVELS = set(range(1, 13))
COURSE_RESOURCE_MAX_BYTES = 200 * 1024 * 1024


def requested_language(serializer):
    request = serializer.context.get("request")
    if request is None:
        return "en"
    return normalize_language(request.headers.get("Accept-Language", "en").split(",")[0].strip())


class CourseStudentSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    username = serializers.CharField()
    email = serializers.EmailField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    full_name = serializers.SerializerMethodField()
    enrolled_at = serializers.DateTimeField()

    def get_full_name(self, obj):
        return obj.get_full_name() or obj.username


class SubjectSerializer(serializers.ModelSerializer):
    teacher_name = serializers.SerializerMethodField()
    course_count = serializers.IntegerField(read_only=True, default=0)
    student_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Subject
        fields = [
            "id",
            "name",
            "description",
            "grade_level",
            "teacher_name",
            "course_count",
            "student_count",
            "created_at",
        ]
        read_only_fields = ["id", "teacher_name", "course_count", "student_count", "created_at"]

    def get_teacher_name(self, obj):
        return obj.teacher.get_full_name() or obj.teacher.username

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["name"] = localize_curriculum_name(
            data["name"],
            requested_language(self),
        )
        data["description"] = localize_curriculum_name(
            data["description"],
            requested_language(self),
        )
        return data

    def validate_grade_level(self, value):
        if value not in VALID_GRADE_LEVELS:
            raise serializers.ValidationError("Grade level must be a number from 1 to 12.")
        return value


class LearnerSubjectSerializer(SubjectSerializer):
    is_enrolled = serializers.SerializerMethodField()

    class Meta(SubjectSerializer.Meta):
        fields = SubjectSerializer.Meta.fields + ["is_enrolled"]

    def get_is_enrolled(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        return SubjectEnrollment.objects.filter(student=request.user, subject=obj).exists()


class CourseSerializer(serializers.ModelSerializer):
    teacher_name = serializers.SerializerMethodField()
    subject_id = serializers.PrimaryKeyRelatedField(
        source="subject",
        queryset=Subject.objects.select_related("teacher").all(),
        write_only=True,
        required=False,
    )
    subject = serializers.CharField(source="subject.name", read_only=True)
    grade_level = serializers.CharField(source="subject.grade_level", read_only=True)
    student_count = serializers.IntegerField(read_only=True, default=0)
    resource_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Course
        fields = [
            "id",
            "title",
            "description",
            "subject_id",
            "subject",
            "grade_level",
            "status",
            "order_index",
            "teacher_name",
            "student_count",
            "resource_count",
            "created_at",
        ]
        read_only_fields = ["id", "teacher_name", "created_at"]

    def get_teacher_name(self, obj):
        return obj.teacher.get_full_name() or obj.teacher.username

    def to_representation(self, instance):
        data = super().to_representation(instance)
        language = requested_language(self)
        data["title"] = localize_curriculum_name(data["title"], language)
        data["subject"] = localize_curriculum_name(data["subject"], language)
        data["description"] = localize_curriculum_name(data["description"], language)
        return data

    def validate_status(self, value):
        allowed_statuses = {"draft", "active", "archived"}
        normalized_value = value.lower()
        if normalized_value not in allowed_statuses:
            raise serializers.ValidationError(
                "Status must be draft, active, or archived."
            )
        return normalized_value

    def validate(self, attrs):
        request = self.context.get("request")
        subject = attrs.get("subject") or self.context.get("subject") or getattr(self.instance, "subject", None)
        if self.instance is None and subject is None:
            raise serializers.ValidationError({"subject_id": "This field is required."})
        if "subject" not in attrs and self.context.get("subject") is not None:
            attrs["subject"] = self.context["subject"]
        if request and request.user.is_authenticated and subject and subject.teacher_id != request.user.id:
            raise serializers.ValidationError(
                {"subject_id": "You can only use subjects that belong to you."}
            )
        return attrs


class LearnerCourseSerializer(CourseSerializer):
    is_enrolled = serializers.SerializerMethodField()

    class Meta(CourseSerializer.Meta):
        fields = CourseSerializer.Meta.fields + ["is_enrolled"]

    def get_is_enrolled(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        return SubjectEnrollment.objects.filter(
            student=request.user,
            subject=obj.subject,
        ).exists()


class CourseResourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = CourseResource
        fields = [
            "id",
            "file_name",
            "file",
            "file_size",
            "is_style_example",
            "source_type",
            "curriculum_country",
            "education_track",
            "academic_year",
            "edition",
            "unit_title",
            "chapter_title",
            "processing_status",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "file_size",
            "curriculum_country",
            "processing_status",
            "created_at",
        ]
        extra_kwargs = {
            "file_name": {"required": False},
        }

    def validate_file_name(self, value):
        normalized_value = value.strip()
        if not normalized_value:
            raise serializers.ValidationError("File name cannot be empty.")
        return normalized_value

    def validate_file(self, value):
        return validate_pdf_or_txt(
            value,
            max_bytes=COURSE_RESOURCE_MAX_BYTES,
            size_label="Course resources",
        )


class ResourceProcessingJobSerializer(serializers.ModelSerializer):
    resource_id = serializers.IntegerField(read_only=True)
    course_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = ResourceProcessingJob
        fields = [
            "id",
            "resource_id",
            "course_id",
            "file_name",
            "status",
            "progress_percent",
            "current_step",
            "error_message",
            "attempt_count",
            "queued_at",
            "started_at",
            "completed_at",
            "updated_at",
        ]
        read_only_fields = fields


class SyllabusSerializer(serializers.ModelSerializer):
    subject_id = serializers.IntegerField(read_only=True)
    subject_name = serializers.CharField(source="subject.name", read_only=True)
    content = serializers.SerializerMethodField()
    revision_count = serializers.IntegerField(source="revisions.count", read_only=True)

    class Meta:
        model = Syllabus
        fields = [
            "id",
            "subject_id",
            "subject_name",
            "generated_content",
            "edited_content",
            "content",
            "revision_count",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "subject_id",
            "subject_name",
            "generated_content",
            "content",
            "revision_count",
            "updated_at",
        ]

    def get_content(self, obj):
        return obj.edited_content or obj.generated_content

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["subject_name"] = localize_curriculum_name(
            data["subject_name"],
            requested_language(self),
        )
        return data

    def validate_edited_content(self, value):
        normalized_value = value.strip()
        if not normalized_value:
            raise serializers.ValidationError("Syllabus content cannot be empty.")
        return normalized_value


class SyllabusGenerateSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True, max_length=10000)
    language = serializers.ChoiceField(choices=["en", "ar"], default="en")
    overwrite = serializers.BooleanField(default=False)
