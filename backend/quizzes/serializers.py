from rest_framework import serializers
from ai_tutor.services.language_service import localize_curriculum_name, normalize_language

from .models import Quiz, QuizAnswer, QuizAttempt, QuizQuestion, QuizQuestionRubric


def requested_language(serializer):
    request = serializer.context.get("request")
    if request is None:
        return "en"
    return normalize_language(request.headers.get("Accept-Language", "en").split(",")[0].strip())


class QuizRubricCriterionSerializer(serializers.Serializer):
    name = serializers.CharField()
    description = serializers.CharField()
    max_points = serializers.IntegerField(min_value=0)

    def to_representation(self, instance):
        criterion = dict(instance or {})
        criterion.setdefault("name", criterion.get("label", "Criterion"))
        criterion.setdefault("description", "")
        criterion.setdefault(
            "max_points",
            criterion.get("max_score", 0),
        )
        return super().to_representation(criterion)


class QuizQuestionRubricSerializer(serializers.ModelSerializer):
    criteria = QuizRubricCriterionSerializer(many=True)

    class Meta:
        model = QuizQuestionRubric
        fields = ["instructions", "max_score", "criteria", "created_at", "updated_at"]


class QuizQuestionPublicSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuizQuestion
        fields = ["id", "question_type", "question_text", "options"]


class QuizQuestionResultSerializer(serializers.ModelSerializer):
    rubric = QuizQuestionRubricSerializer(read_only=True)

    class Meta:
        model = QuizQuestion
        fields = [
            "id",
            "question_type",
            "question_text",
            "options",
            "correct_option",
            "explanation",
            "expected_answer",
            "rubric",
        ]


class QuizListSerializer(serializers.ModelSerializer):
    course_id = serializers.IntegerField(read_only=True)
    course_title = serializers.SerializerMethodField()
    question_count = serializers.IntegerField(read_only=True)
    attempt_count = serializers.SerializerMethodField()
    best_score = serializers.SerializerMethodField()
    latest_attempt_id = serializers.SerializerMethodField()
    latest_attempt_at = serializers.SerializerMethodField()

    class Meta:
        model = Quiz
        fields = [
            "id",
            "course_id",
            "course_title",
            "title",
            "difficulty_level",
            "question_count",
            "attempt_count",
            "best_score",
            "latest_attempt_id",
            "latest_attempt_at",
            "created_at",
        ]

    def get_attempts(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return QuizAttempt.objects.none()
        return QuizAttempt.objects.filter(quiz=obj, student=request.user)

    def get_course_title(self, obj):
        return localize_curriculum_name(
            obj.course.title,
            requested_language(self),
        )

    def get_attempt_count(self, obj):
        return self.get_attempts(obj).count()

    def get_best_score(self, obj):
        attempts = self.get_attempts(obj)
        if not attempts.exists():
            return None
        return max(attempt.score for attempt in attempts)

    def get_latest_attempt(self, obj):
        return self.get_attempts(obj).order_by("-attempted_at", "-id").first()

    def get_latest_attempt_id(self, obj):
        latest_attempt = self.get_latest_attempt(obj)
        return latest_attempt.id if latest_attempt else None

    def get_latest_attempt_at(self, obj):
        latest_attempt = self.get_latest_attempt(obj)
        return latest_attempt.attempted_at if latest_attempt else None


class QuizDetailSerializer(serializers.ModelSerializer):
    course_id = serializers.IntegerField(read_only=True)
    course_title = serializers.SerializerMethodField()
    questions = QuizQuestionPublicSerializer(many=True, read_only=True)

    class Meta:
        model = Quiz
        fields = [
            "id",
            "course_id",
            "course_title",
            "title",
            "difficulty_level",
            "questions",
            "created_at",
        ]

    def get_course_title(self, obj):
        return localize_curriculum_name(
            obj.course.title,
            requested_language(self),
        )


class SubmittedAnswerSerializer(serializers.Serializer):
    question_id = serializers.IntegerField()
    selected_option = serializers.CharField(max_length=10, required=False, allow_blank=True)
    written_answer = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        selected_option = attrs.get("selected_option", "")
        written_answer = attrs.get("written_answer", "")
        if not selected_option and not written_answer:
            raise serializers.ValidationError("Provide either a selected option or a written answer.")
        return attrs


class QuizSubmitSerializer(serializers.Serializer):
    answers = SubmittedAnswerSerializer(many=True)
    language = serializers.ChoiceField(choices=["en", "ar"], default="en")

    def validate_answers(self, value):
        if not value:
            raise serializers.ValidationError("Submit at least one answer.")
        return value


class QuizAnswerResultSerializer(serializers.ModelSerializer):
    question = QuizQuestionResultSerializer(read_only=True)
    score = serializers.SerializerMethodField()

    class Meta:
        model = QuizAnswer
        fields = [
            "id",
            "question",
            "selected_option",
            "written_answer",
            "ai_score",
            "ai_feedback",
            "ai_criterion_scores",
            "teacher_score",
            "teacher_feedback",
            "teacher_criterion_scores",
            "grading_status",
            "is_correct",
            "score",
        ]

    def get_score(self, obj):
        if obj.teacher_score is not None:
            return obj.teacher_score
        if obj.ai_score is not None:
            return obj.ai_score
        if obj.is_correct is True:
            return 100
        if obj.is_correct is False:
            return 0
        return None


class QuizAttemptResultSerializer(serializers.ModelSerializer):
    quiz_id = serializers.IntegerField(read_only=True)
    quiz_title = serializers.CharField(source="quiz.title", read_only=True)
    course_id = serializers.IntegerField(source="quiz.course_id", read_only=True)
    course_title = serializers.SerializerMethodField()
    student_id = serializers.IntegerField(read_only=True)
    student_name = serializers.SerializerMethodField()
    latest_attempt_id = serializers.SerializerMethodField()
    is_latest_attempt = serializers.SerializerMethodField()
    answers = QuizAnswerResultSerializer(many=True, read_only=True)

    class Meta:
        model = QuizAttempt
        fields = [
            "id",
            "quiz_id",
            "quiz_title",
            "course_id",
            "course_title",
            "student_id",
            "student_name",
            "latest_attempt_id",
            "is_latest_attempt",
            "score",
            "attempted_at",
            "answers",
        ]

    def get_student_name(self, obj):
        return obj.student.get_full_name() or obj.student.username

    def get_course_title(self, obj):
        return localize_curriculum_name(
            obj.quiz.course.title,
            requested_language(self),
        )

    def get_latest_attempt_id(self, obj):
        latest_attempt = (
            QuizAttempt.objects.filter(student=obj.student, quiz=obj.quiz)
            .order_by("-attempted_at", "-id")
            .first()
        )
        return latest_attempt.id if latest_attempt else None

    def get_is_latest_attempt(self, obj):
        return self.get_latest_attempt_id(obj) == obj.id


class QuizAttemptReviewAnswerSerializer(serializers.Serializer):
    answer_id = serializers.IntegerField()
    teacher_score = serializers.IntegerField(required=False, allow_null=True, min_value=0, max_value=100)
    teacher_feedback = serializers.CharField(required=False, allow_blank=True)


class QuizAttemptReviewSerializer(serializers.Serializer):
    answers = QuizAttemptReviewAnswerSerializer(many=True)

    def validate_answers(self, value):
        if not value:
            raise serializers.ValidationError("Provide at least one reviewed answer.")
        return value


class QuizGenerateSerializer(serializers.Serializer):
    language = serializers.ChoiceField(choices=["en", "ar"], default="en")
