import csv
import secrets
import string
from pathlib import Path

from django.contrib.auth import authenticate
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import StudentProfile, TeacherProfile, User
from courses.models import Course, ResourceProcessingJob, Subject, SubjectEnrollment


ACCOUNT_GROUPS = (
    {
        "subject_name": "English - Scientific Baccalaureate",
        "grade_level": 12,
        "teacher": {
            "username": "teacher_english_bac",
            "email": "english.teacher@edumind.local",
            "first_name": "Rana",
            "last_name": "Al-Hassan",
            "bio": "English teacher for the Scientific Baccalaureate curriculum.",
        },
        "student_prefix": "english_bac",
    },
    {
        "subject_name": "Social Studies - Grade 9",
        "grade_level": 9,
        "teacher": {
            "username": "teacher_social_grade9",
            "email": "social.teacher@edumind.local",
            "first_name": "Omar",
            "last_name": "Al-Khatib",
            "bio": "Social Studies teacher for the Grade 9 Syrian curriculum.",
        },
        "student_prefix": "social_g9",
    },
)


STUDENT_NAMES = (
    ("Lina", "Al-Hassan"),
    ("Yazan", "Darwish"),
    ("Maya", "Al-Ahmad"),
    ("Khaled", "Haddad"),
    ("Nour", "Al-Khatib"),
    ("Samer", "Hamdan"),
    ("Jana", "Mahmoud"),
    ("Tareq", "Nasser"),
    ("Rama", "Youssef"),
    ("Adam", "Mustafa"),
    ("Salma", "Ibrahim"),
    ("Laith", "Saleh"),
)


def generate_password():
    """Create a readable strong initial password accepted by Django validators."""
    alphabet = string.ascii_letters + string.digits
    random_part = "".join(secrets.choice(alphabet) for _ in range(10))
    return f"Edu!{random_part}9"


class Command(BaseCommand):
    help = (
        "Create dedicated curriculum teachers and persistent student accounts, "
        "assign subjects, and export their initial credentials."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--output",
            type=Path,
            default=Path("generated_credentials/curriculum_accounts.csv"),
            help="CSV path for initial credentials.",
        )
        parser.add_argument(
            "--students-per-subject",
            type=int,
            default=12,
            choices=range(10, 16),
            metavar="10-15",
        )

    def handle(self, *args, **options):
        output_path = options["output"].resolve()
        student_count = options["students_per_subject"]
        if student_count > len(STUDENT_NAMES):
            raise CommandError(
                f"Only {len(STUDENT_NAMES)} student names are configured."
            )

        subjects = {}
        for group in ACCOUNT_GROUPS:
            matches = Subject.objects.filter(
                name=group["subject_name"],
                grade_level=group["grade_level"],
            ).order_by("id")
            if matches.count() != 1:
                raise CommandError(
                    f'Expected one subject named "{group["subject_name"]}" at '
                    f'Grade {group["grade_level"]}; found {matches.count()}.'
                )
            subjects[group["subject_name"]] = matches.get()

        credentials = []
        created_users = 0
        created_enrollments = 0

        with transaction.atomic():
            for group in ACCOUNT_GROUPS:
                subject = subjects[group["subject_name"]]
                teacher_data = group["teacher"]
                teacher, was_created = User.objects.get_or_create(
                    username=teacher_data["username"],
                    defaults={
                        "email": teacher_data["email"],
                        "first_name": teacher_data["first_name"],
                        "last_name": teacher_data["last_name"],
                        "role": User.TEACHER,
                        "is_active": True,
                    },
                )
                if not was_created and teacher.role != User.TEACHER:
                    raise CommandError(
                        f'Username "{teacher.username}" already belongs to a non-teacher.'
                    )

                teacher_password = generate_password()
                teacher.email = teacher_data["email"]
                teacher.first_name = teacher_data["first_name"]
                teacher.last_name = teacher_data["last_name"]
                teacher.role = User.TEACHER
                teacher.is_active = True
                teacher.set_password(teacher_password)
                teacher.save()
                TeacherProfile.objects.update_or_create(
                    user=teacher,
                    defaults={"bio": teacher_data["bio"]},
                )
                created_users += int(was_created)

                subject.teacher = teacher
                subject.save(update_fields=["teacher", "updated_at"])
                course_ids = list(subject.courses.values_list("id", flat=True))
                Course.objects.filter(id__in=course_ids).update(teacher=teacher)
                ResourceProcessingJob.objects.filter(course_id__in=course_ids).update(
                    teacher=teacher
                )

                credentials.append(
                    {
                        "role": "teacher",
                        "subject": subject.name,
                        "grade_level": subject.grade_level,
                        "username": teacher.username,
                        "email": teacher.email,
                        "password": teacher_password,
                    }
                )

                for index, (first_name, last_name) in enumerate(
                    STUDENT_NAMES[:student_count], start=1
                ):
                    username = f'{group["student_prefix"]}_student_{index:02d}'
                    email = f'{username}@edumind.local'
                    student, was_created = User.objects.get_or_create(
                        username=username,
                        defaults={
                            "email": email,
                            "first_name": first_name,
                            "last_name": last_name,
                            "role": User.STUDENT,
                            "is_active": True,
                        },
                    )
                    if not was_created and student.role != User.STUDENT:
                        raise CommandError(
                            f'Username "{student.username}" belongs to a non-student.'
                        )

                    password = generate_password()
                    student.email = email
                    student.first_name = first_name
                    student.last_name = last_name
                    student.role = User.STUDENT
                    student.is_active = True
                    student.set_password(password)
                    student.save()
                    StudentProfile.objects.update_or_create(
                        user=student,
                        defaults={"grade_level": str(subject.grade_level)},
                    )
                    _, enrollment_created = SubjectEnrollment.objects.get_or_create(
                        student=student,
                        subject=subject,
                    )
                    created_users += int(was_created)
                    created_enrollments += int(enrollment_created)

                    credentials.append(
                        {
                            "role": "student",
                            "subject": subject.name,
                            "grade_level": subject.grade_level,
                            "username": student.username,
                            "email": student.email,
                            "password": password,
                        }
                    )

            # Verify credentials before committing any account or ownership changes.
            for row in credentials:
                if authenticate(
                    username=row["username"],
                    password=row["password"],
                ) is None:
                    raise CommandError(
                        f'Authentication verification failed for "{row["username"]}".'
                    )

            output_path.parent.mkdir(parents=True, exist_ok=True)
            with output_path.open("w", newline="", encoding="utf-8-sig") as output_file:
                writer = csv.DictWriter(
                    output_file,
                    fieldnames=(
                        "role",
                        "subject",
                        "grade_level",
                        "username",
                        "email",
                        "password",
                    ),
                )
                writer.writeheader()
                writer.writerows(credentials)

        self.stdout.write(
            self.style.SUCCESS(
                f"Provisioned {len(ACCOUNT_GROUPS)} teachers and "
                f"{student_count * len(ACCOUNT_GROUPS)} students "
                f"({created_users} new users, {created_enrollments} new enrollments). "
                f"Credentials: {output_path}"
            )
        )
