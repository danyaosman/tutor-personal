from django.db import models

from accounts.models import User
from courses.models import Course


class Quiz(models.Model):
    LEVELS = [
        ("easy", "Easy"),
        ("medium", "Medium"),
        ("hard", "Hard"),
    ]

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="quizzes",
    )

    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="practice_quizzes",
        null=True,
        blank=True,
    )

    title = models.CharField(max_length=255)

    difficulty_level = models.CharField(
        max_length=20,
        choices=LEVELS,
    )

    created_at = models.DateTimeField(auto_now_add=True)


class QuizQuestion(models.Model):
    QUESTION_TYPES = [
        ("multiple_choice", "Multiple Choice"),
        ("free_text", "Free Text"),
    ]

    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.CASCADE,
        related_name="questions",
    )

    question_type = models.CharField(
        max_length=20,
        choices=QUESTION_TYPES,
        default="multiple_choice",
    )

    question_text = models.TextField()

    options = models.JSONField(default=list, blank=True)

    correct_option = models.CharField(
        max_length=10,
        blank=True,
        default="",
    )

    explanation = models.TextField(
        blank=True,
        default="",
    )

    expected_answer = models.TextField(
        blank=True,
        default="",
    )


class QuizQuestionRubric(models.Model):
    question = models.OneToOneField(
        QuizQuestion,
        on_delete=models.CASCADE,
        related_name="rubric",
    )

    instructions = models.TextField()

    max_score = models.PositiveIntegerField(default=100)

    criteria = models.JSONField(default=list)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)


class QuizAttempt(models.Model):
    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
    )

    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.CASCADE,
    )

    score = models.IntegerField()

    attempted_at = models.DateTimeField(auto_now_add=True)


class QuizAnswer(models.Model):
    GRADING_STATUS_CHOICES = [
        ("pending", "Pending"),
        ("ai_graded", "AI Graded"),
        ("teacher_reviewed", "Teacher Reviewed"),
    ]

    attempt = models.ForeignKey(
        QuizAttempt,
        on_delete=models.CASCADE,
        related_name="answers",
    )

    question = models.ForeignKey(
        QuizQuestion,
        on_delete=models.CASCADE,
    )

    selected_option = models.CharField(
        max_length=10,
        blank=True,
        default="",
    )

    written_answer = models.TextField(
        blank=True,
        default="",
    )

    ai_score = models.IntegerField(
        null=True,
        blank=True,
    )

    ai_feedback = models.TextField(
        blank=True,
        default="",
    )

    ai_criterion_scores = models.JSONField(
        default=dict,
        blank=True,
    )

    teacher_score = models.IntegerField(
        null=True,
        blank=True,
    )

    teacher_feedback = models.TextField(
        blank=True,
        default="",
    )

    teacher_criterion_scores = models.JSONField(
        default=dict,
        blank=True,
    )

    grading_status = models.CharField(
        max_length=20,
        choices=GRADING_STATUS_CHOICES,
        default="pending",
    )

    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_quiz_answers",
    )

    reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    is_correct = models.BooleanField(
        null=True,
        blank=True,
    )


class QuizAnswerCorrection(models.Model):
    answer = models.ForeignKey(
        QuizAnswer,
        on_delete=models.CASCADE,
        related_name="corrections",
    )

    reviewer = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="quiz_answer_corrections",
    )

    score = models.IntegerField(
        null=True,
        blank=True,
    )

    feedback = models.TextField(
        blank=True,
        default="",
    )

    created_at = models.DateTimeField(auto_now_add=True)


class TeacherGradingCalibration(models.Model):
    teacher = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="grading_calibrations",
    )
    source_answer_id = models.PositiveBigIntegerField(unique=True)
    course_title = models.CharField(max_length=255)
    question_text = models.TextField()
    student_answer = models.TextField()
    ai_score = models.IntegerField(null=True, blank=True)
    ai_feedback = models.TextField(blank=True, default="")
    teacher_score = models.IntegerField()
    teacher_feedback = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
