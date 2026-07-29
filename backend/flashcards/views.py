from django.db.models import Count
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from edu.throttles import MutationScopedRateThrottle

from accounts.permissions import IsStudent
from courses.access import get_student_grade_level, student_can_access_course
from courses.models import Course
from .models import FlashcardSet
from .serializers import (
    FlashcardGenerateSerializer,
    FlashcardSetDetailSerializer,
    FlashcardSetListSerializer,
)
from .services import generate_flashcard_set_for_course


def get_enrolled_course(user, course_pk):
    course = get_object_or_404(Course, pk=course_pk, status="active")
    if not student_can_access_course(user, course):
        return None
    return course


def learner_flashcard_set_queryset(user):
        grade_level = get_student_grade_level(user)
        if grade_level is None:
            return FlashcardSet.objects.none()
        return (
            FlashcardSet.objects.filter(
                student=user,
                course__status="active",
                course__subject__enrollments__student=user,
                course__subject__grade_level=grade_level,
            )
            .select_related("course")
        .prefetch_related("cards")
        .annotate(card_count=Count("cards", distinct=True))
        .distinct()
        .order_by("-created_at")
    )


class LearnerFlashcardSetListView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsStudent]

    def get(self, request):
        serializer = FlashcardSetListSerializer(
            learner_flashcard_set_queryset(request.user),
            many=True,
            context={"request": request},
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class GenerateFlashcardSetView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsStudent]
    throttle_classes = [MutationScopedRateThrottle]
    throttle_scope = "ai_generation"

    def post(self, request, course_pk):
        course = get_enrolled_course(request.user, course_pk)
        if not course:
            return Response(
                {"detail": "Enroll in this course before generating flashcards."},
                status=status.HTTP_403_FORBIDDEN,
            )

        request_serializer = FlashcardGenerateSerializer(data=request.data)
        request_serializer.is_valid(raise_exception=True)

        try:
            card_set = generate_flashcard_set_for_course(
                request.user,
                course,
                count=request_serializer.validated_data["card_count"],
                language=request_serializer.validated_data["language"],
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        card_set = (
            FlashcardSet.objects.filter(pk=card_set.pk)
            .select_related("course")
            .prefetch_related("cards")
            .annotate(card_count=Count("cards", distinct=True))
            .get()
        )
        serializer = FlashcardSetDetailSerializer(
            card_set,
            context={"request": request},
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class LearnerFlashcardSetDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsStudent]

    def get(self, request, set_pk):
        card_set = get_object_or_404(
            learner_flashcard_set_queryset(request.user),
            pk=set_pk,
        )
        serializer = FlashcardSetDetailSerializer(
            card_set,
            context={"request": request},
        )
        return Response(serializer.data, status=status.HTTP_200_OK)

    def delete(self, request, set_pk):
        card_set = get_object_or_404(
            learner_flashcard_set_queryset(request.user),
            pk=set_pk,
        )
        card_set.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
