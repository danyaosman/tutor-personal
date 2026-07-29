from rest_framework import serializers
from ai_tutor.services.language_service import localize_curriculum_name, normalize_language

from .models import Flashcard, FlashcardSet


def requested_language(serializer):
    request = serializer.context.get("request")
    if request is None:
        return "en"
    return normalize_language(request.headers.get("Accept-Language", "en").split(",")[0].strip())


class FlashcardSerializer(serializers.ModelSerializer):
    class Meta:
        model = Flashcard
        fields = ["id", "front", "back"]


class FlashcardSetListSerializer(serializers.ModelSerializer):
    course_id = serializers.IntegerField(read_only=True)
    course_title = serializers.SerializerMethodField()
    card_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = FlashcardSet
        fields = ["id", "course_id", "course_title", "title", "card_count", "created_at"]

    def get_course_title(self, obj):
        return localize_curriculum_name(
            obj.course.title,
            requested_language(self),
        )


class FlashcardSetDetailSerializer(serializers.ModelSerializer):
    course_id = serializers.IntegerField(read_only=True)
    course_title = serializers.SerializerMethodField()
    cards = FlashcardSerializer(many=True, read_only=True)

    class Meta:
        model = FlashcardSet
        fields = ["id", "course_id", "course_title", "title", "cards", "created_at"]

    def get_course_title(self, obj):
        return localize_curriculum_name(
            obj.course.title,
            requested_language(self),
        )


class FlashcardGenerateSerializer(serializers.Serializer):
    card_count = serializers.IntegerField(min_value=1, max_value=30, required=False, default=10)
    language = serializers.ChoiceField(choices=["en", "ar"], default="en")
