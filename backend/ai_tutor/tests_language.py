from types import SimpleNamespace

from django.test import SimpleTestCase

from ai_tutor.services.language_service import (
    option_keys,
    text_matches_language,
)
from quizzes.services import fallback_mixed_questions, questions_match_language


class ContentLanguageTests(SimpleTestCase):
    def test_arabic_uses_arabic_quiz_option_keys(self):
        self.assertEqual(option_keys("ar"), ("ا", "ب", "ج", "د"))
        self.assertEqual(option_keys("en"), ("A", "B", "C", "D"))

    def test_language_validation_distinguishes_arabic_and_english(self):
        self.assertTrue(text_matches_language("اشرح الفكرة الأساسية بوضوح.", "ar"))
        self.assertFalse(text_matches_language("Explain the main idea clearly.", "ar"))
        self.assertTrue(text_matches_language("Explain the main idea clearly.", "en"))

    def test_arabic_fallback_is_unique_and_uses_arabic_keys(self):
        resource = SimpleNamespace(file_name="biology.pdf")
        chunk = SimpleNamespace(
            resource=resource,
            page_number=1,
            content=(
                "تمتص النباتات ضوء الشمس لإنتاج الطاقة الكيميائية. "
                "يخزن الجلوكوز الطاقة التي تحتاج إليها الخلايا لاحقاً. "
                "تنظم الثغور دخول غاز ثاني أكسيد الكربون إلى الورقة. "
                "تنتج التفاعلات الضوئية جزيئات غنية بالطاقة. "
                "تستخدم دورة كالفن هذه الجزيئات لبناء السكريات. "
                "يؤدي الكلوروفيل دوراً أساسياً في امتصاص الضوء."
            ),
        )

        questions = fallback_mixed_questions([chunk], language="ar")

        self.assertEqual(len(questions), 5)
        self.assertEqual(
            [option["key"] for option in questions[0]["options"]],
            ["ا", "ب", "ج", "د"],
        )
        self.assertEqual(len({question["question_text"] for question in questions}), 5)
        self.assertTrue(questions_match_language(questions, "ar"))
