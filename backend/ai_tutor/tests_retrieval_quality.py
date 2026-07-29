from types import SimpleNamespace

from django.test import SimpleTestCase, override_settings

from ai_tutor.services.arabic_normalization import normalize_for_retrieval
from ai_tutor.services.chat_service import build_grounded_answer
from ai_tutor.services.query_analyzer import QueryAnalyzer
from ai_tutor.services.rerank_service import ReRankService
from ai_tutor.services.retrieval_service import RetrievalService


class ArabicRetrievalNormalizationTests(SimpleTestCase):
    def test_normalizes_diacritics_tatweel_alef_and_digits(self):
        self.assertEqual(
            normalize_for_retrieval("  الإِنْسَــان ١٢  "),
            "الانسان 12",
        )

    def test_does_not_mutate_the_original_display_text(self):
        original = "الإِنْسَــان"
        normalize_for_retrieval(original)
        self.assertEqual(original, "الإِنْسَــان")

    def test_arabic_spelling_variants_match_during_reranking(self):
        chunk = SimpleNamespace(content="يدرس علم الأحياء الكائنات الحية.")
        self.assertGreater(
            ReRankService.keyword_score("ما هو علم الاحياء؟", chunk),
            0,
        )

    def test_diacritized_reasoning_question_is_detected(self):
        self.assertEqual(QueryAnalyzer.analyze("عَلِّل أهمية الماء"), "reasoning")


class RetrievalRelevanceTests(SimpleTestCase):
    @override_settings(RAG_MAX_COSINE_DISTANCE=0.75, RAG_MIN_KEYWORD_OVERLAP=0.34)
    def test_rejects_distant_chunk_without_lexical_support(self):
        chunk = SimpleNamespace(
            content="تشرح هذه الفقرة قوانين الحركة.",
            distance=0.92,
        )
        self.assertFalse(
            RetrievalService.is_relevant("كيف تحدث عملية البناء الضوئي؟", chunk)
        )

    @override_settings(RAG_MAX_COSINE_DISTANCE=0.75, RAG_MIN_KEYWORD_OVERLAP=0.34)
    def test_keeps_strong_lexical_match_even_when_distance_is_weak(self):
        chunk = SimpleNamespace(
            content="البناء الضوئي عملية تصنع فيها النباتات الغذاء.",
            distance=0.92,
        )
        self.assertTrue(
            RetrievalService.is_relevant("اشرح البناء الضوئي", chunk)
        )

    def test_empty_retrieval_explains_that_course_support_is_insufficient(self):
        answer = build_grounded_answer("Unrelated question", [], language="en")
        self.assertIn("not find enough relevant information", answer)

    def test_empty_retrieval_message_respects_arabic_language(self):
        answer = build_grounded_answer("سؤال غير مرتبط", [], language="ar")
        self.assertIn("لم أجد معلومات مرتبطة وكافية", answer)
