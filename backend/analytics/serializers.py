from rest_framework import serializers
from ai_tutor.services.language_service import localize_curriculum_name, normalize_language
from edu.upload_validation import validate_pdf_or_txt

from .models import TeachingStyleExample, TeachingStyleResource, WeaknessReport

DIGITAL_TWIN_RESOURCE_MAX_BYTES = 50 * 1024 * 1024


def requested_language(serializer):
    request = serializer.context.get("request")
    if request is None:
        return "en"
    return normalize_language(request.headers.get("Accept-Language", "en").split(",")[0].strip())


class WeaknessReportSerializer(serializers.ModelSerializer):
    student_id = serializers.IntegerField(read_only=True)
    student_username = serializers.CharField(source="student.username", read_only=True)
    student_name = serializers.SerializerMethodField()
    course_id = serializers.IntegerField(read_only=True)
    course_title = serializers.SerializerMethodField()

    class Meta:
        model = WeaknessReport
        fields = [
            "id",
            "student_id",
            "student_username",
            "student_name",
            "course_id",
            "course_title",
            "weakness_summary",
            "weak_topics",
            "generated_at",
        ]

    def get_student_name(self, obj):
        return obj.student.get_full_name() or obj.student.username

    def get_course_title(self, obj):
        return localize_curriculum_name(
            obj.course.title,
            requested_language(self),
        )


class WeaknessReportGenerateSerializer(serializers.Serializer):
    student_id = serializers.IntegerField(required=False)


class TeachingStyleExampleSerializer(serializers.ModelSerializer):
    course_id = serializers.IntegerField(read_only=True, allow_null=True)
    course_title = serializers.SerializerMethodField()

    class Meta:
        model = TeachingStyleExample
        fields = [
            "id",
            "course_id",
            "course_title",
            "example_text",
            "source_file_url",
        ]
        read_only_fields = ["id", "course_id", "course_title"]
        extra_kwargs = {
            "source_file_url": {"required": False, "allow_blank": True},
        }

    def validate_example_text(self, value):
        normalized_value = value.strip()
        if not normalized_value:
            raise serializers.ValidationError("Example text cannot be empty.")
        return normalized_value

    def get_course_title(self, obj):
        if obj.course is None:
            return None
        return localize_curriculum_name(
            obj.course.title,
            requested_language(self),
        )


class TeachingStyleResourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = TeachingStyleResource
        fields = [
            "id",
            "file_name",
            "file",
            "file_size",
            "processing_status",
            "created_at",
        ]
        read_only_fields = ["id", "file_name", "file_size", "processing_status", "created_at"]

    def validate_file(self, value):
        return validate_pdf_or_txt(
            value,
            max_bytes=DIGITAL_TWIN_RESOURCE_MAX_BYTES,
            size_label="Digital Twin reference files",
        )
