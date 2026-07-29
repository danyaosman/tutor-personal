from .models import SubjectEnrollment


VALID_GRADE_LEVELS = set(range(1, 13))


def get_student_grade_level(user):
    """Return a student's configured grade as an integer, or None."""
    profile = getattr(user, "student_profile", None)
    try:
        grade_level = int(profile.grade_level) if profile else None
    except (TypeError, ValueError):
        return None
    return grade_level if grade_level in VALID_GRADE_LEVELS else None


def student_can_access_subject(user, subject):
    """A learner must be enrolled and still belong to the subject's grade."""
    return (
        get_student_grade_level(user) == subject.grade_level
        and SubjectEnrollment.objects.filter(student=user, subject=subject).exists()
    )


def student_can_access_course(user, course):
    return course.status == "active" and student_can_access_subject(user, course.subject)
