from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("courses", "0006_resourceprocessingjob"),
    ]

    operations = [
        migrations.AddField(
            model_name="courseresource",
            name="academic_year",
            field=models.CharField(blank=True, default="", max_length=20),
        ),
        migrations.AddField(
            model_name="courseresource",
            name="chapter_title",
            field=models.CharField(blank=True, default="", max_length=255),
        ),
        migrations.AddField(
            model_name="courseresource",
            name="curriculum_country",
            field=models.CharField(default="SY", max_length=2),
        ),
        migrations.AddField(
            model_name="courseresource",
            name="edition",
            field=models.CharField(blank=True, default="", max_length=100),
        ),
        migrations.AddField(
            model_name="courseresource",
            name="education_track",
            field=models.CharField(
                blank=True,
                choices=[
                    ("", "Not specified"),
                    ("general", "General"),
                    ("scientific", "Scientific"),
                    ("literary", "Literary"),
                    ("vocational", "Vocational"),
                    ("other", "Other"),
                ],
                default="",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="courseresource",
            name="source_type",
            field=models.CharField(
                choices=[
                    ("official_textbook", "Official textbook"),
                    ("teacher_notes", "Teacher notes"),
                    ("worksheet", "Worksheet"),
                    ("supplementary", "Supplementary material"),
                ],
                default="supplementary",
                max_length=30,
            ),
        ),
        migrations.AddField(
            model_name="courseresource",
            name="unit_title",
            field=models.CharField(blank=True, default="", max_length=255),
        ),
    ]
