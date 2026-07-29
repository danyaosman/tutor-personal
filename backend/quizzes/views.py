from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from edu.throttles import MutationScopedRateThrottle

from accounts.permissions import IsStudent
from ai_tutor.services.language_service import localized_text
from courses.access import get_student_grade_level, student_can_access_course
from courses.models import Course

from .models import (
    Quiz,
    QuizAnswer,
    QuizAnswerCorrection,
    QuizAttempt,
    TeacherGradingCalibration,
)
from .serializers import (
    QuizAttemptResultSerializer,
    QuizAttemptReviewSerializer,
    QuizDetailSerializer,
    QuizGenerateSerializer,
    QuizListSerializer,
    QuizSubmitSerializer,
)
from .services import generate_quiz_for_course, grade_free_text_answer


def get_enrolled_course(user, course_pk):
    course = get_object_or_404(Course, pk=course_pk, status="active")
    if not student_can_access_course(user, course):
        return None
    return course


def learner_quiz_queryset(user):
    grade_level = get_student_grade_level(user)
    if grade_level is None:
        return Quiz.objects.none()
    return (
        Quiz.objects.filter(
            course__status="active",
            course__subject__enrollments__student=user,
            course__subject__grade_level=grade_level,
            student=user,
        )
        .select_related("course")
        .prefetch_related("questions")
        .annotate(question_count=Count("questions", distinct=True))
        .distinct()
        .order_by("-created_at")
    )


def canonical_option_key(question, submitted_value):
    """Return the stored option key matching the learner's submitted value."""
    submitted = str(submitted_value or "").strip()
    option_keys = [
        str(option.get("key", "")).strip()
        for option in (question.options or [])
        if isinstance(option, dict) and str(option.get("key", "")).strip()
    ]
    for option_key in option_keys:
        if submitted == option_key:
            return option_key
        if submitted.isascii() and option_key.isascii():
            if submitted.casefold() == option_key.casefold():
                return option_key
    return ""


def latest_attempt_id_for_student_quiz(student, quiz):
    return (
        QuizAttempt.objects.filter(student=student, quiz=quiz)
        .order_by("-attempted_at", "-id")
        .values_list("id", flat=True)
        .first()
    )


def calculate_attempt_score(attempt):
    # Query fresh rows so a teacher review is reflected immediately even when the
    # attempt was originally loaded with prefetched answers.
    answers = list(QuizAnswer.objects.filter(attempt=attempt))
    if not answers:
        return 0

    total_score = 0
    for answer in answers:
        if answer.teacher_score is not None:
            total_score += answer.teacher_score
        elif answer.ai_score is not None:
            total_score += answer.ai_score
        elif answer.is_correct is True:
            total_score += 100
        elif answer.is_correct is False:
            total_score += 0
    return round(total_score / len(answers))


class LearnerQuizListView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsStudent]

    def get(self, request):
        serializer = QuizListSerializer(
            learner_quiz_queryset(request.user),
            many=True,
            context={"request": request},
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class GenerateQuizView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsStudent]
    throttle_classes = [MutationScopedRateThrottle]
    throttle_scope = "ai_generation"

    def post(self, request, course_pk):
        course = get_enrolled_course(request.user, course_pk)
        if not course:
            return Response(
                {"detail": "Enroll in this course before generating a quiz."},
                status=status.HTTP_403_FORBIDDEN,
            )

        request_serializer = QuizGenerateSerializer(data=request.data)
        request_serializer.is_valid(raise_exception=True)

        try:
            quiz = generate_quiz_for_course(
                course,
                student=request.user,
                language=request_serializer.validated_data["language"],
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        quiz = (
            Quiz.objects.filter(pk=quiz.pk)
            .select_related("course")
            .prefetch_related("questions")
            .annotate(question_count=Count("questions", distinct=True))
            .get()
        )
        serializer = QuizDetailSerializer(quiz, context={"request": request})
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class LearnerQuizDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsStudent]

    def get(self, request, quiz_pk):
        quiz = get_object_or_404(
            learner_quiz_queryset(request.user),
            pk=quiz_pk,
        )
        serializer = QuizDetailSerializer(quiz, context={"request": request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    def delete(self, request, quiz_pk):
        quiz = get_object_or_404(
            learner_quiz_queryset(request.user).filter(student=request.user),
            pk=quiz_pk,
        )
        quiz.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class SubmitQuizAttemptView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsStudent]
    throttle_classes = [MutationScopedRateThrottle]
    throttle_scope = "ai_grading"

    def post(self, request, quiz_pk):
        quiz = get_object_or_404(
            Quiz.objects.filter(
                course__status="active",
                course__subject__enrollments__student=request.user,
                student=request.user,
            )
            .prefetch_related("questions")
            .distinct(),
            pk=quiz_pk,
        )
        request_serializer = QuizSubmitSerializer(data=request.data)
        request_serializer.is_valid(raise_exception=True)
        language = request_serializer.validated_data["language"]

        submitted_answers = {
            answer["question_id"]: {
                "selected_option": answer.get("selected_option", "").strip(),
                "written_answer": answer.get("written_answer", "").strip(),
            }
            for answer in request_serializer.validated_data["answers"]
        }
        questions = list(quiz.questions.order_by("id"))
        expected_question_ids = {question.id for question in questions}
        submitted_question_ids = [
            answer["question_id"] for answer in request_serializer.validated_data["answers"]
        ]
        if (
            len(submitted_question_ids) != len(set(submitted_question_ids))
            or set(submitted_question_ids) != expected_question_ids
        ):
            return Response(
                {
                    "answers": localized_text(
                        language,
                        "Answer every quiz question once before submitting.",
                        "أجب عن كل سؤال مرة واحدة قبل تسليم الاختبار.",
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        for question in questions:
            submission = submitted_answers[question.id]
            if question.question_type == "free_text":
                if not submission["written_answer"]:
                    return Response(
                        {
                            "answers": localized_text(
                                language,
                                "Write an answer for the free-text question before submitting.",
                                "اكتب إجابة للسؤال النصي قبل تسليم الاختبار.",
                            )
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
            else:
                canonical_key = canonical_option_key(
                    question,
                    submission["selected_option"],
                )
                if not canonical_key:
                    return Response(
                        {
                            "answers": localized_text(
                                language,
                                "Choose one of the available options for every multiple-choice question.",
                                "اختر أحد الخيارات المتاحة لكل سؤال اختيار من متعدد.",
                            )
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                submission["selected_option"] = canonical_key
        attempt = QuizAttempt.objects.create(student=request.user, quiz=quiz, score=0)

        answer_rows = []
        for question in questions:
            submission = submitted_answers.get(question.id, {})
            selected_option = submission.get("selected_option", "")
            written_answer = submission.get("written_answer", "")

            if question.question_type == "free_text":
                grading = grade_free_text_answer(
                    question,
                    written_answer,
                    quiz.course,
                    language=language,
                )
                answer_rows.append(
                    QuizAnswer(
                        attempt=attempt,
                        question=question,
                        written_answer=written_answer,
                        ai_score=grading["score"],
                        ai_feedback=grading["feedback"],
                        ai_criterion_scores=grading["criterion_scores"],
                        grading_status=grading["grading_status"],
                        is_correct=grading["is_correct"],
                    )
                )
            else:
                is_correct = selected_option == question.correct_option
                answer_rows.append(
                    QuizAnswer(
                        attempt=attempt,
                        question=question,
                        selected_option=selected_option,
                        is_correct=is_correct,
                        grading_status="ai_graded",
                        ai_score=100 if is_correct else 0,
                        ai_feedback=question.explanation,
                    )
                )

        QuizAnswer.objects.bulk_create(answer_rows)

        attempt.score = calculate_attempt_score(attempt)
        attempt.save(update_fields=["score"])
        attempt = QuizAttempt.objects.prefetch_related(
            "answers__question",
            "answers__question__rubric",
        ).get(pk=attempt.pk)
        serializer = QuizAttemptResultSerializer(attempt, context={"request": request})
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class QuizAttemptDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_attempt_queryset(self, request):
        attempts = QuizAttempt.objects.select_related(
            "student",
            "quiz",
            "quiz__course",
            "quiz__course__teacher",
        ).prefetch_related("answers__question", "answers__question__rubric")

        if request.user.role == "student":
            return attempts.filter(student=request.user)
        if request.user.role == "teacher":
            return attempts.filter(quiz__course__teacher=request.user)
        return attempts.none()

    def get(self, request, attempt_pk):
        attempt = get_object_or_404(self.get_attempt_queryset(request), pk=attempt_pk)
        serializer = QuizAttemptResultSerializer(attempt, context={"request": request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request, attempt_pk):
        if request.user.role != "teacher":
            return Response(status=status.HTTP_403_FORBIDDEN)

        attempt = get_object_or_404(self.get_attempt_queryset(request), pk=attempt_pk)
        latest_attempt_id = latest_attempt_id_for_student_quiz(attempt.student, attempt.quiz)
        if latest_attempt_id != attempt.id:
            return Response(
                {"detail": "Only the latest attempt can be reviewed."},
                status=status.HTTP_409_CONFLICT,
            )

        serializer = QuizAttemptReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        answers_by_id = {
            answer.id: answer
            for answer in attempt.answers.select_related("question", "question__rubric")
        }
        free_text_answers = [
            answer for answer in answers_by_id.values() if answer.question.question_type == "free_text"
        ]
        if not free_text_answers:
            return Response(
                {"detail": "This attempt does not contain any free-text answers to review."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        for answer_data in serializer.validated_data["answers"]:
            answer = answers_by_id.get(answer_data["answer_id"])
            if answer is None:
                return Response(
                    {"detail": "One or more reviewed answers do not belong to this attempt."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if answer.question.question_type != "free_text":
                return Response(
                    {"detail": "Only free-text answers can be reviewed."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            teacher_score = answer_data.get("teacher_score")
            if teacher_score is None:
                teacher_score = answer.ai_score if answer.ai_score is not None else 0
            teacher_feedback = answer_data.get("teacher_feedback", "")

            answer.teacher_score = teacher_score
            answer.teacher_feedback = teacher_feedback
            answer.teacher_criterion_scores = dict(answer.ai_criterion_scores or {})
            answer.reviewed_by = request.user
            answer.reviewed_at = timezone.now()
            answer.grading_status = "teacher_reviewed"
            answer.is_correct = teacher_score >= 50
            answer.save(
                update_fields=[
                    "teacher_score",
                    "teacher_feedback",
                    "teacher_criterion_scores",
                    "reviewed_by",
                    "reviewed_at",
                    "grading_status",
                    "is_correct",
                ]
            )
            TeacherGradingCalibration.objects.update_or_create(
                source_answer_id=answer.id,
                defaults={
                    "teacher": request.user,
                    "course_title": attempt.quiz.course.title,
                    "question_text": answer.question.question_text,
                    "student_answer": answer.written_answer,
                    "ai_score": answer.ai_score,
                    "ai_feedback": answer.ai_feedback,
                    "teacher_score": teacher_score,
                    "teacher_feedback": teacher_feedback,
                },
            )
            QuizAnswerCorrection.objects.create(
                answer=answer,
                reviewer=request.user,
                score=teacher_score,
                feedback=teacher_feedback,
            )

        attempt.score = calculate_attempt_score(attempt)
        attempt.save(update_fields=["score"])
        attempt = QuizAttempt.objects.prefetch_related(
            "answers__question",
            "answers__question__rubric",
        ).get(pk=attempt.pk)
        response_serializer = QuizAttemptResultSerializer(
            attempt,
            context={"request": request},
        )
        return Response(response_serializer.data, status=status.HTTP_200_OK)
