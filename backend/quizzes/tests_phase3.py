from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import StudentProfile
from ai_tutor.models import ResourceChunk
from analytics.models import TeachingStyleExample
from courses.models import Course, CourseResource, Subject, SubjectEnrollment

from .models import (
    Quiz,
    QuizAnswer,
    QuizAnswerCorrection,
    QuizAttempt,
    QuizQuestion,
    QuizQuestionRubric,
    TeacherGradingCalibration,
)
from .services import (
    build_teacher_grading_guidance,
    concise_feedback,
    generate_quiz_for_course,
    grade_free_text_answer,
)
from .views import calculate_attempt_score

User = get_user_model()


@override_settings(AI_API_KEY="")
class QuizPhase3APITests(APITestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username="phase3-tutor",
            password="StrongPassword123!",
            role=User.TEACHER,
        )
        self.student = User.objects.create_user(
            username="phase3-student",
            password="StrongPassword123!",
            role=User.STUDENT,
        )
        StudentProfile.objects.create(user=self.student, grade_level="10")
        self.subject = Subject.objects.create(
            teacher=self.teacher,
            name="Biology",
            description="Biology subject",
            grade_level=10,
        )
        self.course = Course.objects.create(
            teacher=self.teacher,
            title="Cell Structure",
            description="Learn cell structure.",
            subject=self.subject,
            status="active",
        )
        SubjectEnrollment.objects.create(student=self.student, subject=self.subject)

    def add_processed_course_resource(self):
        resource = CourseResource.objects.create(
            course=self.course,
            file_name="biology-notes.pdf",
            file="course_resources/biology-notes.pdf",
            file_size=1024,
            processing_status="completed",
        )
        ResourceChunk.objects.create(
            resource=resource,
            chunk_index=0,
            page_number=1,
            content=(
                "Chloroplasts capture light energy during photosynthesis. "
                "Chlorophyll absorbs specific wavelengths of visible light. "
                "The light-dependent reactions generate ATP and NADPH. "
                "The Calvin cycle uses those molecules to build sugars. "
                "Stomata regulate the carbon dioxide entering a leaf. "
                "Glucose stores chemical energy that the plant can use later."
            ),
        )

    def create_free_text_quiz(self):
        quiz = Quiz.objects.create(
            course=self.course,
            student=self.student,
            title="Biology Reflection Quiz",
            difficulty_level="medium",
        )
        question = QuizQuestion.objects.create(
            quiz=quiz,
            question_type="free_text",
            question_text="Explain the role of chloroplasts in photosynthesis.",
            expected_answer="Chloroplasts convert light energy into chemical energy.",
        )
        QuizQuestionRubric.objects.create(
            question=question,
            instructions="Score the answer for accuracy, completeness, and clarity.",
            max_score=100,
            criteria=[
                {
                    "name": "Accuracy",
                    "description": "Mentions the main biological role.",
                    "max_points": 40,
                },
                {
                    "name": "Completeness",
                    "description": "Includes the important supporting idea.",
                    "max_points": 35,
                },
                {
                    "name": "Clarity",
                    "description": "Explains the idea clearly.",
                    "max_points": 25,
                },
            ],
        )
        return quiz, question

    def test_student_can_delete_their_practice_quiz_and_attempts(self):
        quiz, question = self.create_free_text_quiz()
        self.submit_attempt(quiz, question, question.expected_answer)

        response = self.client.delete(
            reverse("learner-quiz-detail", kwargs={"quiz_pk": quiz.id})
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Quiz.objects.filter(pk=quiz.id).exists())
        self.assertFalse(QuizAttempt.objects.filter(quiz_id=quiz.id).exists())

    def test_student_cannot_delete_a_legacy_shared_quiz(self):
        quiz = Quiz.objects.create(
            course=self.course,
            title="Legacy Shared Quiz",
            difficulty_level="medium",
        )
        self.client.force_authenticate(user=self.student)

        response = self.client.delete(
            reverse("learner-quiz-detail", kwargs={"quiz_pk": quiz.id})
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(Quiz.objects.filter(pk=quiz.id).exists())

    def submit_attempt(self, quiz, question, written_answer):
        self.client.force_authenticate(user=self.student)
        response = self.client.post(
            reverse("submit-quiz-attempt", kwargs={"quiz_pk": quiz.id}),
            {
                "answers": [
                    {
                        "question_id": question.id,
                        "written_answer": written_answer,
                    }
                ]
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        return response

    def test_teacher_can_review_latest_free_text_attempt_and_store_correction(self):
        quiz, question = self.create_free_text_quiz()
        submit_response = self.submit_attempt(
            quiz,
            question,
            "Chloroplasts turn light into energy for the plant.",
        )
        attempt_id = submit_response.data["id"]
        answer_id = submit_response.data["answers"][0]["id"]

        self.client.force_authenticate(user=self.teacher)
        review_response = self.client.patch(
            reverse("quiz-attempt-detail", kwargs={"attempt_pk": attempt_id}),
            {
                "answers": [
                    {
                        "answer_id": answer_id,
                        "teacher_score": 90,
                        "teacher_feedback": "Strong answer.",
                    }
                ]
            },
            format="json",
        )

        self.assertEqual(review_response.status_code, status.HTTP_200_OK)
        self.assertTrue(review_response.data["is_latest_attempt"])
        self.assertEqual(review_response.data["score"], 90)
        self.assertEqual(review_response.data["answers"][0]["teacher_score"], 90)
        self.assertEqual(review_response.data["answers"][0]["grading_status"], "teacher_reviewed")

        answer = QuizAnswer.objects.get(pk=answer_id)
        self.assertEqual(answer.teacher_score, 90)
        self.assertEqual(answer.teacher_feedback, "Strong answer.")
        self.assertEqual(answer.grading_status, "teacher_reviewed")
        self.assertEqual(answer.reviewed_by, self.teacher)
        self.assertIsNotNone(answer.reviewed_at)
        calibration = TeacherGradingCalibration.objects.get(source_answer_id=answer.id)
        self.assertEqual(calibration.teacher_score, 90)
        self.assertEqual(calibration.teacher_feedback, "Strong answer.")
        self.assertEqual(answer.teacher_criterion_scores, answer.ai_criterion_scores)
        self.assertEqual(QuizAnswerCorrection.objects.count(), 1)

        correction = QuizAnswerCorrection.objects.get()
        self.assertEqual(correction.answer_id, answer.id)
        self.assertEqual(correction.reviewer, self.teacher)
        self.assertEqual(correction.score, 90)
        self.assertEqual(correction.feedback, "Strong answer.")
        quiz.delete()
        self.assertTrue(
            TeacherGradingCalibration.objects.filter(pk=calibration.pk).exists()
        )

    def test_attempt_detail_accepts_legacy_rubric_criterion_keys(self):
        quiz, question = self.create_free_text_quiz()
        rubric = question.rubric
        rubric.criteria = [
            {
                "label": "Understanding",
                "description": "Explains the central idea.",
                "max_score": 100,
            }
        ]
        rubric.save(update_fields=["criteria"])
        attempt = QuizAttempt.objects.create(
            student=self.student,
            quiz=quiz,
            score=85,
        )
        QuizAnswer.objects.create(
            attempt=attempt,
            question=question,
            written_answer="A grounded explanation.",
            ai_score=85,
            grading_status="ai_graded",
            is_correct=True,
        )
        self.client.force_authenticate(user=self.teacher)

        response = self.client.get(
            reverse("quiz-attempt-detail", kwargs={"attempt_pk": attempt.id})
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        criterion = response.data["answers"][0]["question"]["rubric"]["criteria"][0]
        self.assertEqual(criterion["name"], "Understanding")
        self.assertEqual(criterion["max_points"], 100)

    def test_teacher_cannot_review_non_latest_attempt(self):
        quiz, question = self.create_free_text_quiz()
        first_submit = self.submit_attempt(
            quiz,
            question,
            "The chloroplast helps with photosynthesis.",
        )
        second_submit = self.submit_attempt(
            quiz,
            question,
            "Chloroplasts capture light energy.",
        )

        first_attempt_id = first_submit.data["id"]
        first_answer_id = first_submit.data["answers"][0]["id"]
        self.assertNotEqual(first_attempt_id, second_submit.data["id"])

        self.client.force_authenticate(user=self.teacher)
        review_response = self.client.patch(
            reverse("quiz-attempt-detail", kwargs={"attempt_pk": first_attempt_id}),
            {
                "answers": [
                    {
                        "answer_id": first_answer_id,
                        "teacher_score": 80,
                        "teacher_feedback": "Review should be blocked for older attempts.",
                    }
                ]
            },
            format="json",
        )

        self.assertEqual(review_response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(
            review_response.data["detail"],
            "Only the latest attempt can be reviewed.",
        )
        self.assertEqual(QuizAnswerCorrection.objects.count(), 0)

    def test_generated_quiz_always_contains_four_choices_and_one_free_text_question(self):
        self.add_processed_course_resource()

        quiz = generate_quiz_for_course(self.course)
        question_types = list(
            quiz.questions.order_by("id").values_list("question_type", flat=True)
        )

        self.assertEqual(len(question_types), 5)
        self.assertEqual(question_types.count("multiple_choice"), 4)
        self.assertEqual(question_types.count("free_text"), 1)
        question_texts = list(
            quiz.questions.order_by("id").values_list("question_text", flat=True)
        )
        self.assertEqual(len(set(question_texts)), 5)
        self.assertTrue(
            quiz.questions.get(question_type="free_text").rubric.max_score,
        )

    def test_expected_free_text_answer_receives_full_credit(self):
        quiz, question = self.create_free_text_quiz()

        grading = grade_free_text_answer(
            question,
            question.expected_answer,
            self.course,
        )

        self.assertEqual(grading["score"], 100)
        self.assertTrue(grading["is_correct"])
        self.assertNotIn("Key insight", grading["feedback"])
        self.assertLessEqual(len(grading["feedback"]), 320)

    def test_concise_paraphrase_receives_reasonable_credit(self):
        quiz, question = self.create_free_text_quiz()

        grading = grade_free_text_answer(
            question,
            "Chloroplasts turn sunlight into stored chemical energy.",
            self.course,
        )

        self.assertGreaterEqual(grading["score"], 80)
        self.assertTrue(grading["is_correct"])
        self.assertNotIn("Key insight", grading["feedback"])
        self.assertLessEqual(len(grading["feedback"]), 320)

    def test_ai_feedback_addresses_the_learner_directly(self):
        feedback = concise_feedback(
            (
                "The student correctly identified that photosynthesis produces food and oxygen, "
                "but missed its role in regulating atmospheric carbon dioxide."
            ),
            [],
            "en",
        )

        self.assertEqual(
            feedback,
            (
                "You got this right: photosynthesis produces food and oxygen; "
                "just add its role in regulating atmospheric carbon dioxide."
            ),
        )
        self.assertNotIn("student", feedback.lower())

    @override_settings(
        AI_API_KEY="test-key",
        AI_BASE_URL="https://example.test/api/v1",
        AI_MODEL="test-model",
        AI_REQUEST_TIMEOUT=5,
        AI_SITE_URL="http://localhost",
        AI_APP_NAME="EduMind Tests",
    )
    @patch("quizzes.services.requests.post")
    def test_quiz_feedback_uses_digital_twin_for_tone_only(self, mock_post):
        _, question = self.create_free_text_quiz()
        TeachingStyleExample.objects.create(
            teacher=self.teacher,
            course=None,
            example_text="Respond warmly with a short everyday analogy.",
            source_file_url="",
        )
        mock_post.return_value.ok = True
        mock_post.return_value.json.return_value = {
            "choices": [
                {
                    "message": {
                        "content": (
                            '{"fully_correct": false, "score": 85, '
                            '"criterion_scores": {"Accuracy": 35, "Completeness": 30, '
                            '"Clarity": 20}, "feedback": "You have the main idea; add the '
                            'energy conversion."}'
                        )
                    }
                }
            ]
        }

        grade_free_text_answer(
            question,
            "Chloroplasts use light during photosynthesis.",
            self.course,
        )

        system_prompt = mock_post.call_args.kwargs["json"]["messages"][0]["content"]
        grading_prompt = mock_post.call_args.kwargs["json"]["messages"][1]["content"]
        self.assertIn("only to shape the tone", system_prompt)
        self.assertIn("short everyday analogy", grading_prompt)

    def test_five_equally_weighted_questions_total_one_hundred(self):
        quiz = Quiz.objects.create(
            course=self.course,
            title="Balanced Biology Quiz",
            difficulty_level="medium",
        )
        attempt = QuizAttempt.objects.create(student=self.student, quiz=quiz, score=0)
        for index in range(4):
            question = QuizQuestion.objects.create(
                quiz=quiz,
                question_type="multiple_choice",
                question_text=f"Multiple-choice question {index + 1}",
                correct_option="A",
            )
            QuizAnswer.objects.create(
                attempt=attempt,
                question=question,
                selected_option="A",
                ai_score=100,
                is_correct=True,
            )
        free_text_question = QuizQuestion.objects.create(
            quiz=quiz,
            question_type="free_text",
            question_text="Explain how the concepts connect.",
            expected_answer="They form one complete process.",
        )
        QuizAnswer.objects.create(
            attempt=attempt,
            question=free_text_question,
            written_answer="They form one complete process.",
            ai_score=100,
            is_correct=True,
        )

        self.assertEqual(calculate_attempt_score(attempt), 100)

        free_text_answer = attempt.answers.get(question=free_text_question)
        free_text_answer.ai_score = 50
        free_text_answer.save(update_fields=["ai_score"])
        self.assertEqual(calculate_attempt_score(attempt), 90)

    def test_teacher_grading_guidance_applies_across_their_courses(self):
        quiz, question = self.create_free_text_quiz()
        attempt = QuizAttempt.objects.create(student=self.student, quiz=quiz, score=92)
        QuizAnswer.objects.create(
            attempt=attempt,
            question=question,
            written_answer="Chloroplasts turn light into chemical energy.",
            ai_score=75,
            ai_feedback="Add more detail.",
            teacher_score=92,
            teacher_feedback="Credit concise answers that identify the correct energy conversion.",
            grading_status="teacher_reviewed",
            reviewed_by=self.teacher,
        )
        second_subject = Subject.objects.create(
            teacher=self.teacher,
            name="Chemistry",
            description="Chemistry subject",
            grade_level=10,
        )
        second_course = Course.objects.create(
            teacher=self.teacher,
            title="Chemical Reactions",
            description="Learn chemical reactions.",
            subject=second_subject,
            status="active",
        )

        guidance = build_teacher_grading_guidance(second_course)

        self.assertIn("Teacher score: 92", guidance)
        self.assertIn("Credit concise answers", guidance)
