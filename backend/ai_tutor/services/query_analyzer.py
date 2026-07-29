import re

from .arabic_normalization import normalize_for_retrieval


class QueryAnalyzer:
    """
    Determines the intent of a student's question.

    The detected intent is later used by the
    ReRankService to slightly favor chunks that are
    more suitable for answering that type of question.

    Supported languages:
    - English
    - Arabic
    """

    SUMMARY_WORDS = {
        # English
        "summarize",
        "summary",
        "overview",
        "outline",

        # Arabic
        "لخص",
        "تلخيص",
        "ملخص",
        "موجز",
    }

    COMPARE_WORDS = {
        # English
        "compare",
        "comparison",
        "difference",
        "differences",
        "versus",
        "vs",
        "similarities",
        "similar",

        # Arabic
        "قارن",
        "مقارنة",
        "الفرق",
        "اختلاف",
        "اختلافات",
        "تشابه",
        "تشابهات",
        "بين",
    }

    EXAMPLE_WORDS = {
        # English
        "example",
        "examples",
        "instance",

        # Arabic
        "مثال",
        "أمثلة",
        "مثالا",
        "مثلاً",
    }

    LIST_WORDS = {
        # English
        "list",
        "enumerate",
        "name",

        # Arabic
        "اذكر",
        "عدد",
        "قائمة",
        "سرد",
    }

    WHY_WORDS = {
        # English
        "why",
        "reason",
        "reasons",
        "cause",
        "causes",

        # Arabic
        "لماذا",
        "ليش",
        "سبب",
        "أسباب",
        "علل",
        "شلون",
    }

    WHAT_WORDS = {
        # English
        "what",
        "define",
        "definition",
        "meaning",

        # Arabic
        "ما",
        "ماهو",
        "ماهي",
        "تعريف",
        "عرف",
        "اشرح",
        "فسر",
    }

    @classmethod
    def analyze(cls, question):
        """
        Returns one of:

        - definition
        - comparison
        - summary
        - example
        - list
        - reasoning
        - general
        """

        question = normalize_for_retrieval(question)

        words = set(
            re.findall(
                r"\w+",
                question,
                flags=re.UNICODE,
            )
        )

        def normalized(words_to_normalize):
            return {normalize_for_retrieval(word) for word in words_to_normalize}

        if words & normalized(cls.COMPARE_WORDS):
            return "comparison"

        if words & normalized(cls.SUMMARY_WORDS):
            return "summary"

        if words & normalized(cls.EXAMPLE_WORDS):
            return "example"

        if words & normalized(cls.LIST_WORDS):
            return "list"

        if words & normalized(cls.WHY_WORDS):
            return "reasoning"

        if words & normalized(cls.WHAT_WORDS):
            return "definition"

        return "general"
