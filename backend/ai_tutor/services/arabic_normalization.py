import re
import unicodedata


ARABIC_DIACRITICS_RE = re.compile(
    "[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]"
)
WHITESPACE_RE = re.compile(r"\s+")

ARABIC_CHARACTER_TRANSLATION = str.maketrans(
    {
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "ٱ": "ا",
        "ى": "ي",
        "ؤ": "و",
        "ئ": "ي",
        "ـ": "",
        "٠": "0",
        "١": "1",
        "٢": "2",
        "٣": "3",
        "٤": "4",
        "٥": "5",
        "٦": "6",
        "٧": "7",
        "٨": "8",
        "٩": "9",
        "۰": "0",
        "۱": "1",
        "۲": "2",
        "۳": "3",
        "۴": "4",
        "۵": "5",
        "۶": "6",
        "۷": "7",
        "۸": "8",
        "۹": "9",
    }
)


def normalize_for_retrieval(text):
    """Normalize Arabic variants for matching without changing stored text."""

    normalized = unicodedata.normalize("NFKC", str(text or "")).lower()
    normalized = ARABIC_DIACRITICS_RE.sub("", normalized)
    normalized = normalized.translate(ARABIC_CHARACTER_TRANSLATION)
    return WHITESPACE_RE.sub(" ", normalized).strip()
