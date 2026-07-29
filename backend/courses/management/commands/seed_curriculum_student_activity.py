from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from ai_tutor.models import ChatMessage, ChatSession
from ai_tutor.services.language_service import localize_curriculum_name
from courses.models import SubjectEnrollment
from flashcards.models import Flashcard, FlashcardSet
from quizzes.models import (
    Quiz,
    QuizAnswer,
    QuizAnswerCorrection,
    QuizAttempt,
    QuizQuestion,
    QuizQuestionRubric,
    TeacherGradingCalibration,
)


STUDENT_PREFIXES = ("english_bac_student_", "social_g9_student_")
ARABIC_STUDENTS_PER_SUBJECT = 9
CHAT_STUDENT_NUMBERS = {1, 3, 6, 10}
OPTION_KEYS = {
    "ar": ("ا", "ب", "ج", "د"),
    "en": ("A", "B", "C", "D"),
}


def localized(language, english, arabic):
    return arabic if language == "ar" else english


def student_number(username):
    try:
        return int(username.rsplit("_", 1)[-1])
    except (TypeError, ValueError):
        return 0


def student_language(student):
    return (
        "ar"
        if 1 <= student_number(student.username) <= ARABIC_STUDENTS_PER_SUBJECT
        else "en"
    )


def localized_course(course, language):
    return localize_curriculum_name(course.title, language)


def localized_subject(subject, language):
    return localize_curriculum_name(subject.name, language)


def localized_description(course, language):
    description = localize_curriculum_name(course.description, language)
    if description:
        return description
    return localized(
        language,
        f"Core ideas and skills from {localized_course(course, language)}.",
        f"الأفكار والمهارات الأساسية في كورس {localized_course(course, language)}.",
    )


def resource_name(course):
    resource = course.resources.filter(processing_status="completed").order_by("id").first()
    return resource.file_name if resource else localized_course(course, "en")


def build_questions(course, language):
    keys = OPTION_KEYS[language]
    course_title = localized_course(course, language)
    subject_title = localized_subject(course.subject, language)
    description = localized_description(course, language)
    source_name = resource_name(course)
    distractors = (
        [
            "موضوع غير مرتبط بالمقرر",
            "نشاط خارج نطاق المادة",
            "مراجعة لا تعتمد على مصادر الكورس",
        ]
        if language == "ar"
        else [
            "A topic unrelated to the curriculum",
            "An activity outside the subject scope",
            "A review that does not use the course resources",
        ]
    )

    return [
        {
            "question_type": "multiple_choice",
            "question_text": localized(
                language,
                f"What is the main focus of {course_title}?",
                f"ما المحور الأساسي في كورس {course_title}؟",
            ),
            "options": [
                {"key": keys[0], "text": description},
                {"key": keys[1], "text": distractors[0]},
                {"key": keys[2], "text": distractors[1]},
                {"key": keys[3], "text": distractors[2]},
            ],
            "correct_option": keys[0],
            "explanation": localized(
                language,
                f"The course description identifies this as the central focus of {course_title}.",
                f"يوضح وصف الكورس أن هذا هو المحور الأساسي في {course_title}.",
            ),
        },
        {
            "question_type": "multiple_choice",
            "question_text": localized(
                language,
                "Which source is directly connected to this course?",
                "أي مصدر يرتبط مباشرة بهذا الكورس؟",
            ),
            "options": [
                {"key": keys[0], "text": source_name},
                {"key": keys[1], "text": localized(language, "An unrelated news article", "مقالة إخبارية غير مرتبطة")},
                {"key": keys[2], "text": localized(language, "A source from another subject", "مصدر من مادة أخرى")},
                {"key": keys[3], "text": localized(language, "An unsourced summary", "ملخص بلا مصدر")},
            ],
            "correct_option": keys[0],
            "explanation": localized(
                language,
                f"{source_name} is attached to the course resources.",
                f"الملف {source_name} مرفق ضمن مصادر الكورس.",
            ),
        },
        {
            "question_type": "multiple_choice",
            "question_text": localized(
                language,
                "What is the best first step when reviewing this course?",
                "ما أفضل خطوة أولى عند مراجعة هذا الكورس؟",
            ),
            "options": [
                {
                    "key": keys[0],
                    "text": localized(
                        language,
                        "Review the course source and identify its key ideas",
                        "مراجعة مصدر الكورس وتحديد أفكاره الأساسية",
                    ),
                },
                {"key": keys[1], "text": localized(language, "Ignore the course materials", "تجاهل مواد الكورس")},
                {"key": keys[2], "text": localized(language, "Memorize unrelated facts", "حفظ معلومات غير مرتبطة")},
                {"key": keys[3], "text": localized(language, "Skip every difficult section", "تجاوز كل جزء صعب")},
            ],
            "correct_option": keys[0],
            "explanation": localized(
                language,
                "Starting with the provided source keeps the review grounded and organized.",
                "البدء بالمصدر المرفق يجعل المراجعة منظمة ومرتبطة بالمحتوى.",
            ),
        },
        {
            "question_type": "multiple_choice",
            "question_text": localized(
                language,
                f"Which subject contains {course_title}?",
                f"إلى أي مادة ينتمي كورس {course_title}؟",
            ),
            "options": [
                {"key": keys[0], "text": subject_title},
                {"key": keys[1], "text": localized(language, "A different grade subject", "مادة من مرحلة مختلفة")},
                {"key": keys[2], "text": localized(language, "An extracurricular club", "نادٍ لا صفي")},
                {"key": keys[3], "text": localized(language, "No school subject", "لا ينتمي إلى مادة دراسية")},
            ],
            "correct_option": keys[0],
            "explanation": localized(
                language,
                f"{course_title} is one of the courses in {subject_title}.",
                f"يُعد {course_title} أحد كورسات مادة {subject_title}.",
            ),
        },
        {
            "question_type": "free_text",
            "question_text": localized(
                language,
                f"In your own words, summarize the learning focus of {course_title} and mention one useful way to review it.",
                f"لخّص بأسلوبك محور التعلّم في {course_title}، واذكر طريقة مفيدة لمراجعته.",
            ),
            "expected_answer": localized(
                language,
                f"{description} A useful review begins with the attached course source, followed by a short summary of its key ideas.",
                f"{description} ويمكن بدء المراجعة بالمصدر المرفق ثم كتابة ملخص قصير لأفكاره الأساسية.",
            ),
            "explanation": localized(
                language,
                "A strong answer explains the course focus and connects the review method to its source.",
                "توضح الإجابة الجيدة محور الكورس وتربط طريقة المراجعة بالمصدر.",
            ),
            "rubric": {
                "instructions": localized(
                    language,
                    "Give credit for an accurate course summary and a practical, source-based review method.",
                    "تُمنح النقاط لملخص دقيق للكورس وطريقة مراجعة عملية تعتمد على المصدر.",
                ),
                "max_score": 100,
                "criteria": [
                    {
                        "name": localized(language, "Course understanding", "فهم محتوى الكورس"),
                        "max_points": 60,
                        "description": localized(
                            language,
                            "Accurately identifies the central learning focus.",
                            "يحدد محور التعلّم الأساسي بدقة.",
                        ),
                    },
                    {
                        "name": localized(language, "Review approach", "طريقة المراجعة"),
                        "max_points": 40,
                        "description": localized(
                            language,
                            "Suggests a useful method connected to the course source.",
                            "يقترح طريقة مفيدة مرتبطة بمصدر الكورس.",
                        ),
                    },
                ],
            },
        },
    ]


def create_quiz(student, course, language, number, completed, timestamp):
    course_title = localized_course(course, language)
    title = localized(
        language,
        f"{course_title} - Practice Quiz {number}",
        f"{course_title} - اختبار تدريبي {number}",
    )
    existing_quiz = Quiz.objects.filter(
        student=student,
        course=course,
        title=title,
    ).first()
    if existing_quiz:
        for rubric in QuizQuestionRubric.objects.filter(question__quiz=existing_quiz):
            normalized_criteria = []
            changed = False
            for criterion in rubric.criteria or []:
                normalized = dict(criterion)
                if "name" not in normalized and "label" in normalized:
                    normalized["name"] = normalized.pop("label")
                    changed = True
                if "max_points" not in normalized and "max_score" in normalized:
                    normalized["max_points"] = normalized.pop("max_score")
                    changed = True
                normalized_criteria.append(normalized)
            if changed:
                rubric.criteria = normalized_criteria
                rubric.save(update_fields=["criteria", "updated_at"])
        return 0, 0

    quiz = Quiz.objects.create(
        student=student,
        course=course,
        title=title,
        difficulty_level="medium",
    )
    Quiz.objects.filter(pk=quiz.pk).update(created_at=timestamp)

    questions = []
    for question_data in build_questions(course, language):
        rubric = question_data.pop("rubric", None)
        question = QuizQuestion.objects.create(quiz=quiz, **question_data)
        questions.append(question)
        if rubric:
            QuizQuestionRubric.objects.create(question=question, **rubric)

    if not completed:
        return 1, 0

    attempt = QuizAttempt.objects.create(student=student, quiz=quiz, score=0)
    QuizAttempt.objects.filter(pk=attempt.pk).update(attempted_at=timestamp + timedelta(hours=2))
    number_value = student_number(student.username)
    free_text_score = 75 + ((number_value - 1) % 5) * 5
    answers = []
    for index, question in enumerate(questions):
        if question.question_type == "free_text":
            written_answer = localized(
                language,
                f"The course focuses on {localized_description(course, language)} I would review the attached source and write down its main ideas.",
                f"يركز الكورس على {localized_description(course, language)} وسأراجع المصدر المرفق وأدوّن أفكاره الأساسية.",
            )
            answer = QuizAnswer.objects.create(
                attempt=attempt,
                question=question,
                written_answer=written_answer,
                ai_score=free_text_score,
                ai_feedback=localized(
                    language,
                    "Good summary. Add one specific example from the course source to make it even stronger.",
                    "ملخص جيد. أضف مثالاً محدداً من مصدر الكورس لتصبح الإجابة أقوى.",
                ),
                ai_criterion_scores={
                    localized(language, "Course understanding", "فهم محتوى الكورس"): round(
                        free_text_score * 0.6
                    ),
                    localized(language, "Review approach", "طريقة المراجعة"): round(
                        free_text_score * 0.4
                    ),
                },
                grading_status="ai_graded",
                is_correct=free_text_score >= 70,
            )
            if number_value % 4 == 0:
                teacher_score = min(100, free_text_score + 5)
                answer.teacher_score = teacher_score
                answer.teacher_feedback = localized(
                    language,
                    "Clear work. Your review plan is practical; keep the summary focused on the source.",
                    "عمل واضح. خطة المراجعة عملية؛ حافظ على ارتباط الملخص بالمصدر.",
                )
                answer.teacher_criterion_scores = {
                    localized(language, "Course understanding", "فهم محتوى الكورس"): round(
                        teacher_score * 0.6
                    ),
                    localized(language, "Review approach", "طريقة المراجعة"): round(
                        teacher_score * 0.4
                    ),
                }
                answer.grading_status = "teacher_reviewed"
                answer.reviewed_by = course.teacher
                answer.reviewed_at = timestamp + timedelta(days=1)
                answer.save()
                QuizAnswerCorrection.objects.create(
                    answer=answer,
                    reviewer=course.teacher,
                    score=teacher_score,
                    feedback=answer.teacher_feedback,
                )
                TeacherGradingCalibration.objects.update_or_create(
                    source_answer_id=answer.id,
                    defaults={
                        "teacher": course.teacher,
                        "course_title": course.title,
                        "question_text": question.question_text,
                        "student_answer": written_answer,
                        "ai_score": free_text_score,
                        "ai_feedback": answer.ai_feedback,
                        "teacher_score": teacher_score,
                        "teacher_feedback": answer.teacher_feedback,
                    },
                )
        else:
            correct = not (
                (index == 1 and number_value % 3 == 0)
                or (index == 3 and number_value % 2 == 0)
            )
            selected_option = (
                question.correct_option
                if correct
                else next(
                    option["key"]
                    for option in question.options
                    if option["key"] != question.correct_option
                )
            )
            answer = QuizAnswer.objects.create(
                attempt=attempt,
                question=question,
                selected_option=selected_option,
                ai_score=100 if correct else 0,
                ai_feedback=localized(
                    language,
                    "Correct—this matches the course information."
                    if correct
                    else "Review the course source once more and focus on the question's key phrase.",
                    "إجابة صحيحة؛ فهي تتوافق مع معلومات الكورس."
                    if correct
                    else "راجع مصدر الكورس مرة أخرى وركز على العبارة الأساسية في السؤال.",
                ),
                grading_status="ai_graded",
                is_correct=correct,
            )
        answers.append(answer)

    attempt.score = round(
        sum(
            answer.teacher_score
            if answer.teacher_score is not None
            else answer.ai_score or 0
            for answer in answers
        )
        / len(answers)
    )
    attempt.save(update_fields=["score"])
    return 1, 1


def flashcard_content(course, language):
    course_title = localized_course(course, language)
    subject_title = localized_subject(course.subject, language)
    description = localized_description(course, language)
    source_name = resource_name(course)
    if language == "ar":
        return [
            (f"ما محور كورس {course_title}؟", description),
            ("إلى أي مادة ينتمي هذا الكورس؟", subject_title),
            ("ما المصدر المرتبط بهذا الكورس؟", source_name),
            ("كيف تبدأ مراجعة هذا الكورس؟", "ابدأ بالمصدر المرفق وحدد الأفكار الأساسية."),
            ("ما فائدة كتابة ملخص قصير؟", "يساعد الملخص على تنظيم الأفكار وتثبيت المعلومات المهمة."),
            ("ماذا تفعل عند مواجهة فكرة صعبة؟", "ارجع إلى المصدر، واقرأ السياق، ثم اطرح سؤالاً محدداً."),
        ]
    return [
        (f"What is the focus of {course_title}?", description),
        ("Which subject contains this course?", subject_title),
        ("Which source is connected to this course?", source_name),
        ("How should you begin reviewing this course?", "Start with the attached source and identify its key ideas."),
        ("Why write a short summary?", "A summary organizes the ideas and reinforces the important information."),
        ("What should you do with a difficult idea?", "Return to the source, read the context, and ask a focused question."),
    ]


def create_flashcard_set(student, course, language, number, timestamp):
    title = localized(
        language,
        f"{localized_course(course, language)} - Review Cards {number}",
        f"{localized_course(course, language)} - بطاقات مراجعة {number}",
    )
    if FlashcardSet.objects.filter(student=student, course=course, title=title).exists():
        return 0
    card_set = FlashcardSet.objects.create(student=student, course=course, title=title)
    FlashcardSet.objects.filter(pk=card_set.pk).update(created_at=timestamp)
    Flashcard.objects.bulk_create(
        [
            Flashcard(set=card_set, front=front, back=back)
            for front, back in flashcard_content(course, language)
        ]
    )
    return 1


def source_reference(course):
    resource = course.resources.filter(processing_status="completed").order_by("id").first()
    if not resource:
        return []
    chunk = resource.chunks.order_by("chunk_index").first()
    if not chunk:
        return []
    return [
        {
            "resource_id": resource.id,
            "page_number": chunk.page_number,
            "chunk_index": chunk.chunk_index,
            "preview": " ".join(chunk.content.split())[:240],
        }
    ]


def chat_pairs(course, language, session_number):
    course_title = localized_course(course, language)
    description = localized_description(course, language)
    source_name = resource_name(course)
    if language == "ar":
        if session_number == 1:
            return (
                f"ما الفكرة الأساسية في {course_title}؟",
                f"يركز الكورس على: {description} ابدأ بمراجعة المصدر {source_name} وحدد الأفكار المتكررة فيه.",
                "كيف أراجع هذا المحتوى قبل الاختبار؟",
                "قسّم المحتوى إلى أفكار قصيرة، واكتب ملخصاً لكل فكرة، ثم اختبر نفسك من دون النظر إلى المصدر.",
            )
        return (
            f"اشرح لي {course_title} بطريقة مبسطة.",
            f"ببساطة، يتناول الكورس: {description} ركز أولاً على المفاهيم الأساسية ثم اربطها بالأمثلة الموجودة في المصدر.",
            "ما السؤال الذي يمكن أن أختبر نفسي به؟",
            f"جرّب أن تجيب: ما أهم فكرة تعلمتها من {course_title}، وما الدليل عليها من المصدر؟",
        )
    if session_number == 1:
        return (
            f"What is the main idea in {course_title}?",
            f"The course focuses on: {description} Start with {source_name} and identify the ideas that appear repeatedly.",
            "How should I review this before a quiz?",
            "Break it into short ideas, summarize each one, and then test yourself without looking at the source.",
        )
    return (
        f"Explain {course_title} in a simple way.",
        f"In simple terms, the course covers: {description} Begin with the core concepts and connect them to examples in the source.",
        "What question can I use to test myself?",
        f"Try answering: What is the most important idea you learned from {course_title}, and what evidence supports it?",
    )


def create_chat_session(student, course, language, number, timestamp):
    title = localized(
        language,
        f"{localized_course(course, language)} review {number}",
        f"مراجعة {localized_course(course, language)} {number}",
    )
    if ChatSession.objects.filter(student=student, course=course, title=title).exists():
        return 0
    session = ChatSession.objects.create(student=student, course=course, title=title)
    ChatSession.objects.filter(pk=session.pk).update(created_at=timestamp)
    messages = []
    references = source_reference(course)
    for index, text in enumerate(chat_pairs(course, language, number)):
        messages.append(
            ChatMessage.objects.create(
                session=session,
                sender="student" if index % 2 == 0 else "ai",
                message_text=text,
                source_references=[] if index % 2 == 0 else references,
            )
        )
    for index, message in enumerate(messages):
        ChatMessage.objects.filter(pk=message.pk).update(
            created_at=timestamp + timedelta(minutes=index * 3)
        )
    return 1


class Command(BaseCommand):
    help = (
        "Seed persistent quiz, flashcard, attempt, and chat-history records for "
        "the provisioned Syrian curriculum students."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Validate the curriculum accounts and report the planned distribution.",
        )

    def handle(self, *args, **options):
        students = list(
            User.objects.filter(
                role=User.STUDENT,
                username__iregex=r"^(english_bac|social_g9)_student_\d{2}$",
            ).order_by("username")
        )
        if not students:
            raise CommandError(
                "No provisioned curriculum students were found. Run "
                "provision_curriculum_accounts first."
            )

        enrollments = {
            enrollment.student_id: enrollment
            for enrollment in SubjectEnrollment.objects.filter(
                student__in=students
            ).select_related("subject")
        }
        missing = [student.username for student in students if student.id not in enrollments]
        if missing:
            raise CommandError(
                "Curriculum students without subject enrollment: " + ", ".join(missing)
            )

        arabic_count = sum(student_language(student) == "ar" for student in students)
        english_count = len(students) - arabic_count
        if options["dry_run"]:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Ready to seed {len(students)} students: {arabic_count} Arabic and "
                    f"{english_count} English. No database records were changed."
                )
            )
            return

        created = {
            "quizzes": 0,
            "attempts": 0,
            "flashcard_sets": 0,
            "chat_sessions": 0,
        }
        now = timezone.now()
        with transaction.atomic():
            for offset, student in enumerate(students):
                enrollment = enrollments[student.id]
                courses = list(
                    enrollment.subject.courses.filter(status="active").order_by(
                        "order_index", "id"
                    )
                )
                if len(courses) < 4:
                    raise CommandError(
                        f'"{enrollment.subject.name}" needs at least four active courses '
                        "to seed varied student activity."
                    )

                language = student_language(student)
                number_value = max(1, student_number(student.username))
                base = (number_value - 1) % len(courses)
                selected_courses = [
                    courses[(base + course_offset) % len(courses)]
                    for course_offset in range(4)
                ]
                activity_time = now - timedelta(days=35 - offset)

                quiz_count, attempt_count = create_quiz(
                    student,
                    selected_courses[0],
                    language,
                    1,
                    True,
                    activity_time,
                )
                created["quizzes"] += quiz_count
                created["attempts"] += attempt_count
                quiz_count, attempt_count = create_quiz(
                    student,
                    selected_courses[1],
                    language,
                    2,
                    False,
                    activity_time + timedelta(days=5),
                )
                created["quizzes"] += quiz_count
                created["attempts"] += attempt_count

                created["flashcard_sets"] += create_flashcard_set(
                    student,
                    selected_courses[2],
                    language,
                    1,
                    activity_time + timedelta(days=2),
                )
                created["flashcard_sets"] += create_flashcard_set(
                    student,
                    selected_courses[3],
                    language,
                    2,
                    activity_time + timedelta(days=7),
                )

                if number_value in CHAT_STUDENT_NUMBERS:
                    created["chat_sessions"] += create_chat_session(
                        student,
                        selected_courses[0],
                        language,
                        1,
                        activity_time + timedelta(days=1),
                    )
                    created["chat_sessions"] += create_chat_session(
                        student,
                        selected_courses[1],
                        language,
                        2,
                        activity_time + timedelta(days=6),
                    )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(students)} curriculum students "
                f"({arabic_count} Arabic, {english_count} English): "
                f'{created["quizzes"]} quizzes, {created["attempts"]} attempts, '
                f'{created["flashcard_sets"]} flashcard sets, and '
                f'{created["chat_sessions"]} chat sessions. Existing seeded records '
                "were preserved."
            )
        )
