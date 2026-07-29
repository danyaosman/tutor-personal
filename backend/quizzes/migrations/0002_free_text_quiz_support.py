from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("quizzes", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="quizquestion",
            name="correct_option",
            field=models.CharField(blank=True, default="", max_length=10),
        ),
        migrations.AddField(
            model_name="quizquestion",
            name="expected_answer",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="quizquestion",
            name="question_type",
            field=models.CharField(
                choices=[("multiple_choice", "Multiple Choice"), ("free_text", "Free Text")],
                default="multiple_choice",
                max_length=20,
            ),
        ),
        migrations.AlterField(
            model_name="quizquestion",
            name="explanation",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AlterField(
            model_name="quizquestion",
            name="options",
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.AlterField(
            model_name="quizanswer",
            name="is_correct",
            field=models.BooleanField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name="quizanswer",
            name="selected_option",
            field=models.CharField(blank=True, default="", max_length=10),
        ),
        migrations.AddField(
            model_name="quizanswer",
            name="ai_feedback",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="quizanswer",
            name="ai_criterion_scores",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name="quizanswer",
            name="ai_score",
            field=models.IntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="quizanswer",
            name="grading_status",
            field=models.CharField(
                choices=[
                    ("pending", "Pending"),
                    ("ai_graded", "AI Graded"),
                    ("teacher_reviewed", "Teacher Reviewed"),
                ],
                default="pending",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="quizanswer",
            name="reviewed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="quizanswer",
            name="reviewed_by",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="reviewed_quiz_answers",
                to="accounts.user",
            ),
        ),
        migrations.AddField(
            model_name="quizanswer",
            name="teacher_feedback",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="quizanswer",
            name="teacher_criterion_scores",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name="quizanswer",
            name="teacher_score",
            field=models.IntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="quizanswer",
            name="written_answer",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.CreateModel(
            name="QuizQuestionRubric",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("instructions", models.TextField()),
                ("max_score", models.PositiveIntegerField(default=100)),
                ("criteria", models.JSONField(default=list)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "question",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="rubric",
                        to="quizzes.quizquestion",
                    ),
                ),
            ],
        ),
        migrations.CreateModel(
            name="QuizAnswerCorrection",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("score", models.IntegerField(blank=True, null=True)),
                ("feedback", models.TextField(blank=True, default="")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "answer",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="corrections",
                        to="quizzes.quizanswer",
                    ),
                ),
                (
                    "reviewer",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="quiz_answer_corrections",
                        to="accounts.user",
                    ),
                ),
            ],
        ),
    ]
