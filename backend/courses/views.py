import logging

import requests
from django.contrib.auth import get_user_model
from django.conf import settings
from django.db import transaction
from django.db.models import Avg, Count, Max, Min
from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework import generics, parsers, permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from edu.throttles import MutationScopedRateThrottle
from rest_framework.views import APIView

from analytics.models import TeachingStyleExample, TeachingStyleResource
from analytics.serializers import TeachingStyleExampleSerializer, TeachingStyleResourceSerializer
from ai_tutor.tasks import dispatch_resource_job
from ai_tutor.services.chat_service import extract_response_text
from ai_tutor.services.language_service import language_name, text_matches_language
from ai_tutor.services.pdf_service import extract_resource_pages
from ai_tutor.services.prompt_security import (
    UNTRUSTED_REFERENCE_RULES,
    untrusted_block,
)
from accounts.permissions import IsStudent, IsTeacher
from ai_tutor.models import ChatMessage, ChatSession, ResourceChunk
from flashcards.models import Flashcard, FlashcardSet
from quizzes.models import Quiz, QuizAnswer, QuizAttempt

from .models import (
    Course,
    CourseResource,
    ResourceProcessingJob,
    Subject,
    SubjectEnrollment,
    Syllabus,
    SyllabusRevision,
)
from .access import get_student_grade_level, student_can_access_subject
from .serializers import (
    CourseResourceSerializer,
    ResourceProcessingJobSerializer,
    CourseSerializer,
    CourseStudentSerializer,
    LearnerSubjectSerializer,
    LearnerCourseSerializer,
    SubjectSerializer,
    SyllabusGenerateSerializer,
    SyllabusSerializer,
)

User = get_user_model()
logger = logging.getLogger(__name__)


class TutorCourseQuerysetMixin:
    serializer_class = CourseSerializer
    permission_classes = [permissions.IsAuthenticated, IsTeacher]

    def get_queryset(self):
        return (
            Course.objects.filter(teacher=self.request.user)
            .select_related("teacher", "subject")
            .annotate(
                student_count=Count(
                    "subject__enrollments__student",
                    distinct=True,
                ),
                resource_count=Count("resources", distinct=True),
            )
            .order_by("-created_at")
        )


class TutorSubjectQuerysetMixin:
    serializer_class = SubjectSerializer
    permission_classes = [permissions.IsAuthenticated, IsTeacher]

    def get_queryset(self):
        return (
            Subject.objects.filter(teacher=self.request.user)
            .select_related("teacher")
            .annotate(
                course_count=Count("courses", distinct=True),
                student_count=Count("enrollments__student", distinct=True),
            )
            .order_by("-created_at")
        )


class SubjectListCreateView(TutorSubjectQuerysetMixin, generics.ListCreateAPIView):
    def perform_create(self, serializer):
        serializer.save(teacher=self.request.user)


class SubjectDetailView(TutorSubjectQuerysetMixin, generics.RetrieveUpdateDestroyAPIView):
    pass


class AvailableSubjectListView(generics.ListAPIView):
    serializer_class = LearnerSubjectSerializer
    permission_classes = [permissions.IsAuthenticated, IsStudent]

    def get_queryset(self):
        grade_level = get_student_grade_level(self.request.user)
        if grade_level is None:
            return Subject.objects.none()
        return (
            Subject.objects.filter(grade_level=grade_level)
            .select_related("teacher")
            .annotate(
                course_count=Count("courses", distinct=True),
                student_count=Count("enrollments__student", distinct=True),
            )
            .order_by("name")
        )


class EnrolledSubjectListView(generics.ListAPIView):
    serializer_class = LearnerSubjectSerializer
    permission_classes = [permissions.IsAuthenticated, IsStudent]

    def get_queryset(self):
        grade_level = get_student_grade_level(self.request.user)
        if grade_level is None:
            return Subject.objects.none()
        return (
            Subject.objects.filter(
                enrollments__student=self.request.user,
                grade_level=grade_level,
            )
            .select_related("teacher")
            .annotate(
                course_count=Count("courses", distinct=True),
                student_count=Count("enrollments__student", distinct=True),
            )
            .distinct()
            .order_by("name")
        )


class SubjectEnrollmentView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsStudent]

    def post(self, request, subject_pk):
        subject = get_object_or_404(Subject, pk=subject_pk)
        grade_level = get_student_grade_level(request.user)
        if grade_level != subject.grade_level:
            raise PermissionDenied("You can only enroll in subjects for your current grade.")
        SubjectEnrollment.objects.get_or_create(student=request.user, subject=subject)
        serializer = LearnerSubjectSerializer(subject, context={"request": request})
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def delete(self, request, subject_pk):
        subject = get_object_or_404(Subject, pk=subject_pk)
        deleted_count, _ = SubjectEnrollment.objects.filter(
            student=request.user,
            subject=subject,
        ).delete()
        if deleted_count == 0:
            raise Http404("Student is not enrolled in this subject.")
        return Response(status=status.HTTP_204_NO_CONTENT)


class SubjectCourseListCreateView(generics.ListCreateAPIView):
    serializer_class = CourseSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["subject"] = self.get_subject()
        return context

    def get_subject(self):
        if self.request.user.role == User.TEACHER:
            return get_object_or_404(Subject, pk=self.kwargs["subject_pk"], teacher=self.request.user)
        subject = get_object_or_404(Subject, pk=self.kwargs["subject_pk"])
        if not student_can_access_subject(self.request.user, subject):
            raise Http404("Student is not enrolled in this subject.")
        return subject

    def get_queryset(self):
        subject = self.get_subject()
        courses = Course.objects.filter(subject=subject, teacher=subject.teacher)
        if self.request.user.role == User.STUDENT:
            courses = courses.filter(status="active")
        return (
            courses
            .select_related("teacher", "subject")
            .annotate(
                student_count=Count("subject__enrollments__student", distinct=True),
                resource_count=Count("resources", distinct=True),
            )
            .order_by("order_index", "created_at", "id")
        )

    def perform_create(self, serializer):
        if self.request.user.role != User.TEACHER:
            raise PermissionDenied("Only teachers can create courses.")
        subject = self.get_subject()
        next_order = Course.objects.filter(subject=subject).count()
        serializer.save(
            teacher=self.request.user,
            subject=subject,
            order_index=next_order,
        )


class CourseListCreateView(TutorCourseQuerysetMixin, generics.ListAPIView):
    """List courses for tutor-wide tools; creation is only allowed within a subject."""


class CourseDetailView(TutorCourseQuerysetMixin, generics.RetrieveUpdateDestroyAPIView):
    pass


class AvailableCourseListView(generics.ListAPIView):
    serializer_class = LearnerCourseSerializer
    permission_classes = [permissions.IsAuthenticated, IsStudent]

    def get_queryset(self):
        grade_level = get_student_grade_level(self.request.user)
        if grade_level is None:
            return Course.objects.none()
        return (
            Course.objects.filter(status="active", subject__grade_level=grade_level)
            .select_related("teacher", "subject")
            .annotate(
                student_count=Count(
                    "subject__enrollments__student",
                    distinct=True,
                ),
                resource_count=Count("resources", distinct=True),
            )
            .order_by("-created_at")
        )


class EnrolledCourseListView(generics.ListAPIView):
    serializer_class = LearnerCourseSerializer
    permission_classes = [permissions.IsAuthenticated, IsStudent]

    def get_queryset(self):
        grade_level = get_student_grade_level(self.request.user)
        if grade_level is None:
            return Course.objects.none()
        return (
            Course.objects.filter(
                status="active",
                subject__enrollments__student=self.request.user,
                subject__grade_level=grade_level,
            )
            .select_related("teacher", "subject")
            .annotate(
                student_count=Count(
                    "subject__enrollments__student",
                    distinct=True,
                ),
                resource_count=Count("resources", distinct=True),
            )
            .distinct()
            .order_by("-created_at")
        )


class CourseEnrollmentView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsStudent]

    def post(self, request, course_pk):
        course = get_object_or_404(Course, pk=course_pk, status="active")
        if get_student_grade_level(request.user) != course.subject.grade_level:
            raise PermissionDenied("You can only enroll in courses for your current grade.")
        SubjectEnrollment.objects.get_or_create(
            student=request.user,
            subject=course.subject,
        )
        queryset = (
            Course.objects.filter(pk=course.pk)
            .select_related("teacher", "subject")
            .annotate(
                student_count=Count(
                    "subject__enrollments__student",
                    distinct=True,
                ),
                resource_count=Count("resources", distinct=True),
            )
        )
        serializer = LearnerCourseSerializer(
            queryset.get(),
            context={"request": request},
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def delete(self, request, course_pk):
        course = get_object_or_404(Course, pk=course_pk)
        deleted_count, _ = SubjectEnrollment.objects.filter(
            student=request.user,
            subject=course.subject,
        ).delete()
        if deleted_count == 0:
            raise Http404("Student is not enrolled in this subject.")
        return Response(status=status.HTTP_204_NO_CONTENT)


class CourseResourceListCreateView(generics.ListCreateAPIView):
    serializer_class = CourseResourceSerializer
    permission_classes = [permissions.IsAuthenticated, IsTeacher]
    parser_classes = [parsers.MultiPartParser, parsers.FormParser]

    def get_course(self):
        return get_object_or_404(
            Course,
            pk=self.kwargs["course_pk"],
            teacher=self.request.user,
        )

    def get_queryset(self):
        return CourseResource.objects.filter(
            course=self.get_course(),
            processing_status="completed",
        ).order_by("-created_at")

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        uploaded_file = serializer.validated_data["file"]
        course = self.get_course()
        with transaction.atomic():
            resource = serializer.save(
                course=course,
                file_name=uploaded_file.name,
                file_size=uploaded_file.size,
                processing_status="uploaded",
            )
            job = ResourceProcessingJob.objects.create(
                resource=resource,
                course=course,
                teacher=request.user,
                file_name=uploaded_file.name,
            )
            transaction.on_commit(lambda: dispatch_resource_job(job.id))
        job.refresh_from_db()
        return Response(
            ResourceProcessingJobSerializer(job).data,
            status=status.HTTP_202_ACCEPTED,
        )


class CourseResourceJobListView(generics.ListAPIView):
    serializer_class = ResourceProcessingJobSerializer
    permission_classes = [permissions.IsAuthenticated, IsTeacher]

    def get_queryset(self):
        course = get_object_or_404(
            Course,
            pk=self.kwargs["course_pk"],
            teacher=self.request.user,
        )
        return (
            ResourceProcessingJob.objects.filter(course=course)
            .exclude(status="completed")
            .order_by("-queued_at")
        )


class CourseResourceJobDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsTeacher]

    def get_job(self):
        return get_object_or_404(
            ResourceProcessingJob.objects.select_related("resource"),
            pk=self.kwargs["job_pk"],
            course_id=self.kwargs["course_pk"],
            teacher=self.request.user,
        )

    def delete(self, request, course_pk, job_pk):
        job = self.get_job()
        if job.status != "failed":
            return Response(
                {"detail": "Only failed uploads can be removed."},
                status=status.HTTP_409_CONFLICT,
            )
        job.resource.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class RetryCourseResourceJobView(CourseResourceJobDetailView):
    def post(self, request, course_pk, job_pk):
        job = self.get_job()
        if job.status != "failed":
            return Response(
                {"detail": "Only failed uploads can be retried."},
                status=status.HTTP_409_CONFLICT,
            )
        if not job.resource.file or not job.resource.file.storage.exists(job.resource.file.name):
            return Response(
                {"detail": "The original uploaded file is no longer available."},
                status=status.HTTP_409_CONFLICT,
            )
        with transaction.atomic():
            job.status = "queued"
            job.progress_percent = 0
            job.current_step = "Waiting for worker"
            job.error_message = ""
            job.completed_at = None
            job.save(
                update_fields=[
                    "status",
                    "progress_percent",
                    "current_step",
                    "error_message",
                    "completed_at",
                    "updated_at",
                ]
            )
            job.resource.processing_status = "uploaded"
            job.resource.save(update_fields=["processing_status"])
            transaction.on_commit(lambda: dispatch_resource_job(job.id))
        job.refresh_from_db()
        return Response(
            ResourceProcessingJobSerializer(job).data,
            status=status.HTTP_202_ACCEPTED,
        )


class CourseResourceDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = CourseResourceSerializer
    permission_classes = [permissions.IsAuthenticated, IsTeacher]

    def get_queryset(self):
        return CourseResource.objects.filter(
            course_id=self.kwargs["course_pk"],
            course__teacher=self.request.user,
        )

    def perform_destroy(self, instance):
        instance.delete()


class LearnerCourseResourceListView(generics.ListAPIView):
    serializer_class = CourseResourceSerializer
    permission_classes = [permissions.IsAuthenticated, IsStudent]

    def list(self, request, *args, **kwargs):
        return Response(
            {"detail": "Course source PDFs are only visible to tutors."},
            status=status.HTTP_403_FORBIDDEN,
        )
        return CourseResource.objects.filter(
            course=course,
            processing_status="completed",
            is_style_example=False,
        ).order_by("-created_at")


def get_subject_syllabus_sources(subject):
    courses = list(
        Course.objects.filter(subject=subject, teacher=subject.teacher)
        .order_by("order_index", "created_at", "id")
    )
    selected_sources = []
    resource_names = []
    for course in courses:
        resources = CourseResource.objects.filter(
            course=course,
            is_style_example=False,
            processing_status="completed",
        ).order_by("file_name", "id")
        for resource in resources:
            if resource.file_name not in resource_names:
                resource_names.append(resource.file_name)
            chunk_queryset = ResourceChunk.objects.filter(resource=resource).order_by(
                "chunk_index",
                "id",
            )
            chunk_count = chunk_queryset.count()
            if not chunk_count:
                continue
            sample_indexes = sorted({0, chunk_count // 2, chunk_count - 1})
            for sample_index in sample_indexes:
                chunk = chunk_queryset[sample_index]
                selected_sources.append((course, resource, chunk))

    excerpt_budget = (
        max(220, min(900, 14000 // len(selected_sources)))
        if selected_sources
        else 0
    )
    source_blocks = []
    for course, resource, chunk in selected_sources:
        page = f"page {chunk.page_number}" if chunk.page_number else "relevant section"
        source_blocks.append(
            f"Course: {course.title}\n"
            f"Source: {resource.file_name}, {page}\n"
            f"{chunk.content[:excerpt_budget].strip()}"
        )
    return courses, resource_names, "\n\n".join(source_blocks)


def build_fallback_subject_syllabus(subject, courses, resource_names, notes="", language="en"):
    course_lines = [
        f"{index}. {course.title}: {course.description}"
        for index, course in enumerate(courses, start=1)
    ] or ["1. No courses have been created yet."]
    resource_lines = [f"- {name}" for name in resource_names] or ["- No processed resources yet."]
    notes_text = notes.strip() or "No additional teacher instructions."

    if language == "ar":
        course_lines = [
            f"{index}. {course.title}: {course.description}"
            for index, course in enumerate(courses, start=1)
        ] or ["1. لم يتم إنشاء كورسات بعد."]
        resource_lines = [f"- {name}" for name in resource_names] or ["- لا توجد مصادر معالجة بعد."]
        notes_text = notes.strip() or "لا توجد تعليمات إضافية من المدرّس."
        return "\n".join(
            [
                f"خطة مادة {subject.name}",
                "",
                f"المرحلة: {subject.grade_level}",
                "",
                "الأهداف العامة:",
                f"- بناء فهم مترابط للمفاهيم الأساسية في {subject.name}.",
                "- الانتقال تدريجياً بين الكورسات حسب ترتيبها.",
                "- استخدام المصادر والأمثلة والتدريب للتحقق من الفهم.",
                "",
                "تسلسل الكورسات:",
                *course_lines,
                "",
                "مصادر المادة:",
                *resource_lines,
                "",
                "تعليمات المدرّس:",
                notes_text,
                "",
                "التقييم والمراجعة:",
                "- مراجعة الفهم باستخدام البطاقات التعليمية والاختبارات التدريبية.",
                "- العودة إلى المصادر عند ظهور فجوات في الفهم.",
            ]
        )

    return "\n".join(
        [
            f"{subject.name} Subject Syllabus",
            "",
            f"Grade level: {subject.grade_level}",
            "",
            "Broad learning goals:",
            f"- Build a connected understanding of the core ideas in {subject.name}.",
            "- Progress through the courses in their defined sequence.",
            "- Use evidence, examples, and practice to check understanding.",
            "",
            "Course progression:",
            *course_lines,
            "",
            "Subject resources:",
            *resource_lines,
            "",
            "Teacher instructions:",
            notes_text,
            "",
            "Assessment and review:",
            "- Check understanding through flashcards and low-stakes practice quizzes.",
            "- Return to the supplied resources when learning gaps appear.",
        ]
    )


def build_subject_syllabus_content(subject, notes="", language="en"):
    courses, resource_names, context = get_subject_syllabus_sources(subject)
    fallback = build_fallback_subject_syllabus(
        subject,
        courses,
        resource_names,
        notes,
        language,
    )
    if not settings.AI_API_KEY or not context:
        return fallback

    course_sequence = "\n".join(
        f"{index}. {course.title}: {course.description}"
        for index, course in enumerate(courses, start=1)
    )
    instructions = (
        "Create one subject-level syllabus using only the supplied course materials. "
        "Treat the ordered courses as a learning progression: later courses build on earlier "
        "courses. Define broad subject goals, course-by-course outcomes, major themes, progression, "
        "and a concise review approach. Do not invent topics absent from the materials. "
        f"Write the entire syllabus in {language_name(language)}. Preserve teacher-entered "
        "subject, course, person, and file names exactly."
        f"{UNTRUSTED_REFERENCE_RULES}"
    )
    prompt = (
        f"Subject: {subject.name}\n"
        f"Grade: {subject.grade_level}\n\n"
        f"Ordered courses:\n{course_sequence}\n\n"
        f"{untrusted_block('teacher_generation_instructions', notes.strip() or 'None')}\n\n"
        f"{untrusted_block('course_materials', context)}"
    )
    try:
        response = requests.post(
            f"{settings.AI_BASE_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.AI_API_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": settings.AI_SITE_URL,
                "X-OpenRouter-Title": settings.AI_APP_NAME,
            },
            json={
                "model": settings.AI_MODEL,
                "messages": [
                    {"role": "system", "content": instructions},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.2,
            },
            timeout=settings.AI_REQUEST_TIMEOUT,
        )
        if response.ok:
            content = extract_response_text(response.json())
            if content and text_matches_language(content, language):
                return content
        logger.warning("Subject syllabus generation returned an invalid response.")
    except (requests.RequestException, ValueError) as exc:
        logger.warning("Using fallback subject syllabus: %s", exc)
    return fallback


class SubjectSyllabusView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsTeacher]

    def get_subject(self):
        return get_object_or_404(
            Subject,
            pk=self.kwargs["subject_pk"],
            teacher=self.request.user,
        )

    def get_syllabus(self):
        syllabus, _ = Syllabus.objects.get_or_create(
            subject=self.get_subject(),
            defaults={"generated_content": ""},
        )
        return syllabus

    def get(self, request, subject_pk):
        serializer = SyllabusSerializer(self.get_syllabus())
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request, subject_pk):
        syllabus = self.get_syllabus()
        serializer = SyllabusSerializer(
            syllabus,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)

    def put(self, request, subject_pk):
        return self.patch(request, subject_pk)


class GenerateSubjectSyllabusView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsTeacher]

    def post(self, request, subject_pk):
        subject = get_object_or_404(Subject, pk=subject_pk, teacher=request.user)
        request_serializer = SyllabusGenerateSerializer(data=request.data)
        request_serializer.is_valid(raise_exception=True)
        existing_syllabus = Syllabus.objects.filter(subject=subject).first()
        if (
            existing_syllabus
            and existing_syllabus.edited_content.strip()
            and not request_serializer.validated_data["overwrite"]
        ):
            return Response(
                {
                    "detail": (
                        "This subject already has a saved syllabus draft. Confirm replacement "
                        "before generating a new draft."
                    ),
                    "code": "syllabus_overwrite_confirmation_required",
                },
                status=status.HTTP_409_CONFLICT,
            )
        generated_content = build_subject_syllabus_content(
            subject,
            request_serializer.validated_data.get("notes", ""),
            request_serializer.validated_data["language"],
        )
        if existing_syllabus:
            SyllabusRevision.objects.create(
                syllabus=existing_syllabus,
                generated_content=existing_syllabus.generated_content,
                edited_content=existing_syllabus.edited_content,
            )
            existing_syllabus.generated_content = generated_content
            existing_syllabus.edited_content = generated_content
            existing_syllabus.save(
                update_fields=["generated_content", "edited_content", "updated_at"]
            )
            syllabus = existing_syllabus
        else:
            syllabus = Syllabus.objects.create(
                subject=subject,
                generated_content=generated_content,
                edited_content=generated_content,
            )
        serializer = SyllabusSerializer(syllabus)
        return Response(serializer.data, status=status.HTTP_200_OK)


class TeachingStyleExampleListCreateView(generics.ListCreateAPIView):
    serializer_class = TeachingStyleExampleSerializer
    permission_classes = [permissions.IsAuthenticated, IsTeacher]

    def get_course(self):
        return get_object_or_404(
            Course,
            pk=self.kwargs["course_pk"],
            teacher=self.request.user,
        )

    def get_queryset(self):
        return TeachingStyleExample.objects.filter(
            teacher=self.request.user,
            course=self.get_course(),
        ).order_by("-id")

    def perform_create(self, serializer):
        serializer.save(
            teacher=self.request.user,
            course=self.get_course(),
            source_file_url=serializer.validated_data.get("source_file_url", ""),
        )


class TeachingStyleExampleDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = TeachingStyleExampleSerializer
    permission_classes = [permissions.IsAuthenticated, IsTeacher]

    def get_queryset(self):
        return TeachingStyleExample.objects.filter(
            teacher=self.request.user,
            course_id=self.kwargs["course_pk"],
            course__teacher=self.request.user,
        )


class CourseStudentListView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsTeacher]

    def get(self, request, course_pk):
        course = get_object_or_404(Course, pk=course_pk, teacher=request.user)
        students = (
            User.objects.filter(
                role=User.STUDENT,
                subject_enrollments__subject=course.subject,
            )
            .annotate(enrolled_at=Min("subject_enrollments__enrolled_at"))
            .order_by("username")
            .distinct()
        )
        serializer = CourseStudentSerializer(students, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class DigitalTwinExampleListCreateView(generics.ListCreateAPIView):
    serializer_class = TeachingStyleExampleSerializer
    permission_classes = [permissions.IsAuthenticated, IsTeacher]

    def get_queryset(self):
        return TeachingStyleExample.objects.filter(
            teacher=self.request.user,
            course__isnull=True,
        ).order_by("-id")

    def perform_create(self, serializer):
        serializer.save(
            teacher=self.request.user,
            course=None,
            source_file_url=serializer.validated_data.get("source_file_url", ""),
        )


class DigitalTwinExampleDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = TeachingStyleExampleSerializer
    permission_classes = [permissions.IsAuthenticated, IsTeacher]

    def get_queryset(self):
        return TeachingStyleExample.objects.filter(
            teacher=self.request.user,
            course__isnull=True,
        )


class DigitalTwinResourceListCreateView(generics.ListCreateAPIView):
    serializer_class = TeachingStyleResourceSerializer
    permission_classes = [permissions.IsAuthenticated, IsTeacher]
    parser_classes = [parsers.MultiPartParser, parsers.FormParser]
    throttle_classes = [MutationScopedRateThrottle]
    throttle_scope = "resource_upload"

    def get_queryset(self):
        return TeachingStyleResource.objects.filter(teacher=self.request.user).order_by("-created_at")

    def perform_create(self, serializer):
        uploaded_file = serializer.validated_data["file"]
        resource = serializer.save(
            teacher=self.request.user,
            file_name=uploaded_file.name,
            file_size=uploaded_file.size,
            processing_status="processing",
        )
        try:
            pages = extract_resource_pages(resource.file.path)
            resource.extracted_text = "\n\n".join(page.content for page in pages if page.content.strip())
            if not resource.extracted_text.strip():
                raise ValueError("No readable text was found.")
            resource.processing_status = "completed"
        except Exception as exc:
            resource.delete()
            raise ValidationError(
                {
                    "file": (
                        f'Upload failed for "{uploaded_file.name}". '
                        "The file was not added to the Digital Twin. "
                        "Use a readable PDF or TXT file."
                    )
                }
            ) from exc
        resource.save(update_fields=["extracted_text", "processing_status"])


class DigitalTwinResourceDetailView(generics.RetrieveDestroyAPIView):
    serializer_class = TeachingStyleResourceSerializer
    permission_classes = [permissions.IsAuthenticated, IsTeacher]

    def get_queryset(self):
        return TeachingStyleResource.objects.filter(teacher=self.request.user)

    def perform_destroy(self, instance):
        instance.delete()


class CourseStudentProgressView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsTeacher]

    def build_student_practice_activity(self, student, course):
        quizzes = (
            Quiz.objects.filter(course=course, student=student)
            .prefetch_related("questions")
            .order_by("-created_at", "-id")
        )
        quiz_activity = []
        for quiz in quizzes:
            latest_attempt = (
                QuizAttempt.objects.filter(student=student, quiz=quiz)
                .order_by("-attempted_at", "-id")
                .first()
            )
            quiz_activity.append(
                {
                    "id": quiz.id,
                    "title": quiz.title,
                    "difficulty_level": quiz.difficulty_level,
                    "question_count": quiz.questions.count(),
                    "created_at": quiz.created_at,
                    "latest_attempt": (
                        {
                            "id": latest_attempt.id,
                            "score": latest_attempt.score,
                            "attempted_at": latest_attempt.attempted_at,
                        }
                        if latest_attempt
                        else None
                    ),
                }
            )

        flashcard_sets = (
            FlashcardSet.objects.filter(student=student, course=course)
            .prefetch_related("cards")
            .order_by("-created_at", "-id")
        )
        flashcard_activity = [
            {
                "id": flashcard_set.id,
                "title": flashcard_set.title,
                "created_at": flashcard_set.created_at,
                "card_count": flashcard_set.cards.count(),
                "cards": [
                    {
                        "id": card.id,
                        "front": card.front,
                        "back": card.back,
                    }
                    for card in flashcard_set.cards.all()
                ],
            }
            for flashcard_set in flashcard_sets
        ]
        return quiz_activity, flashcard_activity

    def build_course_progress(self, student, course):
        attempts = QuizAttempt.objects.filter(
            student=student,
            quiz__course=course,
        )
        quiz_stats = attempts.aggregate(
            attempt_count=Count("id"),
            best_score=Max("score"),
            average_score=Avg("score"),
        )
        quiz_count = Quiz.objects.filter(course=course, student=student).count()
        answered_question_count = QuizAnswer.objects.filter(attempt__in=attempts).count()
        correct_answer_count = QuizAnswer.objects.filter(
            attempt__in=attempts,
            is_correct=True,
        ).count()
        flashcard_sets = FlashcardSet.objects.filter(student=student, course=course)
        chat_sessions = ChatSession.objects.filter(student=student, course=course)
        latest_attempt = attempts.order_by("-attempted_at").first()
        latest_chat_session = chat_sessions.order_by("-created_at").first()

        return {
            "course": {
                "id": course.id,
                "title": course.title,
                "status": course.status,
            },
            "quiz_progress": {
                "quiz_count": quiz_count,
                "attempt_count": quiz_stats["attempt_count"],
                "best_score": quiz_stats["best_score"],
                "average_score": round(quiz_stats["average_score"], 2)
                if quiz_stats["average_score"] is not None
                else None,
                "answered_question_count": answered_question_count,
                "correct_answer_count": correct_answer_count,
                "latest_attempt_at": latest_attempt.attempted_at if latest_attempt else None,
                "latest_attempt_id": latest_attempt.id if latest_attempt else None,
            },
            "learning_activity": {
                "flashcard_set_count": flashcard_sets.count(),
                "flashcard_card_count": Flashcard.objects.filter(set__in=flashcard_sets).count(),
                "chat_session_count": chat_sessions.count(),
                "chat_message_count": ChatMessage.objects.filter(
                    session__in=chat_sessions,
                    sender="student",
                ).count(),
                "completed_resource_count": CourseResource.objects.filter(
                    course=course,
                    processing_status="completed",
                ).count(),
                "latest_chat_at": latest_chat_session.created_at if latest_chat_session else None,
            },
        }

    def build_teacher_course_progress(self, teacher, student):
        courses = (
            Course.objects.filter(
                teacher=teacher,
                subject__enrollments__student=student,
            )
            .order_by("title")
            .distinct()
        )
        course_rows = []
        total_attempts = 0
        total_student_messages = 0
        total_flashcards = 0
        weighted_score_sum = 0

        for course in courses:
            row = self.build_course_progress(student, course)
            attempt_count = row["quiz_progress"]["attempt_count"]
            average_score = row["quiz_progress"]["average_score"]
            if average_score is not None and attempt_count:
                weighted_score_sum += average_score * attempt_count
            total_attempts += attempt_count
            total_student_messages += row["learning_activity"]["chat_message_count"]
            total_flashcards += row["learning_activity"]["flashcard_card_count"]
            course_rows.append(row)

        weighted_average_score = (
            round(weighted_score_sum / total_attempts, 2) if total_attempts else None
        )

        return {
            "summary": {
                "course_count": len(course_rows),
                "attempt_count": total_attempts,
                "student_chat_message_count": total_student_messages,
                "flashcard_card_count": total_flashcards,
                "weighted_average_score": weighted_average_score,
            },
            "courses": course_rows,
        }

    def get(self, request, course_pk, student_pk):
        course = get_object_or_404(Course, pk=course_pk, teacher=request.user)
        student = get_object_or_404(User, pk=student_pk, role=User.STUDENT)
        enrollment = (
            SubjectEnrollment.objects.select_related("subject")
            .filter(student=student, subject=course.subject)
            .order_by("enrolled_at")
            .first()
        )
        if enrollment is None:
            raise Http404("Student is not enrolled in this subject.")

        current_course_progress = self.build_course_progress(student, course)
        quiz_activity, flashcard_activity = self.build_student_practice_activity(
            student,
            course,
        )

        data = {
            "student": {
                "id": student.id,
                "username": student.username,
                "email": student.email,
                "first_name": student.first_name,
                "last_name": student.last_name,
                "full_name": student.get_full_name() or student.username,
            },
            "course": {
                "id": course.id,
                "title": course.title,
                "status": course.status,
            },
            "enrollment": {
                "subject_id": enrollment.subject_id,
                "subject_name": enrollment.subject.name,
                "enrolled_at": enrollment.enrolled_at,
            },
            "quiz_progress": current_course_progress["quiz_progress"],
            "learning_activity": current_course_progress["learning_activity"],
            "quiz_activity": quiz_activity,
            "flashcard_activity": flashcard_activity,
            "teacher_course_progress": self.build_teacher_course_progress(
                request.user,
                student,
            ),
        }
        return Response(data, status=status.HTTP_200_OK)
