from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("courses", "0003_subjectenrollment"),
    ]

    operations = [
        migrations.AddField(
            model_name="course",
            name="order_index",
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.DeleteModel(
            name="Syllabus",
        ),
        migrations.CreateModel(
            name="Syllabus",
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
                ("generated_content", models.TextField()),
                ("edited_content", models.TextField(blank=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "subject",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="syllabus",
                        to="courses.subject",
                    ),
                ),
            ],
        ),
    ]
