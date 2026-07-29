import json
import logging
import re

from django.conf import settings
import requests

from ai_tutor.services.guidance_service import collect_teacher_guidance
from ai_tutor.services.resource_sampling import sample_course_chunks
from ai_tutor.services.language_service import (
    language_name,
    localize_curriculum_name,
    localized_text,
    normalize_language,
    text_matches_language,
)
from ai_tutor.services.prompt_security import (
    UNTRUSTED_REFERENCE_RULES,
    untrusted_block,
)
from .models import Flashcard, FlashcardSet

DEFAULT_CARD_COUNT = 10
MAX_CONTEXT_CHARS = 5000
logger = logging.getLogger(__name__)


def get_course_chunks(course, limit=10, seed=0):
    return sample_course_chunks(course, limit=limit, seed=seed)


def compact_sentence(text):
    normalized = " ".join(text.split())
    sentences = re.split(r"(?<=[.!?])\s+", normalized)
    for sentence in sentences:
        if len(sentence) >= 35:
            return sentence[:320]
    return normalized[:320]


def fallback_cards(chunks, count=DEFAULT_CARD_COUNT, language="en"):
    if not chunks:
        raise ValueError("No processed course resources are available yet.")

    language = normalize_language(language)
    cards = []
    for index in range(count):
        chunk = chunks[index % len(chunks)]
        page = localized_text(
            language,
            f"page {chunk.page_number}" if chunk.page_number else "the course material",
            f"الصفحة {chunk.page_number}" if chunk.page_number else "مادة المقرّر",
        )
        cards.append(
            {
                "front": localized_text(
                    language,
                    f"What is a key idea from {chunk.resource.file_name}, {page}?",
                    f"ما الفكرة الأساسية الواردة في {chunk.resource.file_name}، {page}؟",
                ),
                "back": compact_sentence(chunk.content),
            }
        )
    return cards


def build_context(chunks):
    blocks = []
    for index, chunk in enumerate(chunks, start=1):
        page = f"page {chunk.page_number}" if chunk.page_number else "unknown page"
        blocks.append(
            "\n".join(
                [
                    f"Source {index}: {chunk.resource.file_name}, {page}",
                    chunk.content[:900],
                ]
            )
        )
    return "\n\n".join(blocks)[:MAX_CONTEXT_CHARS]


def extract_json_payload(response_payload):
    choices = response_payload.get("choices")
    if choices:
        content = choices[0].get("message", {}).get("content", "")
    else:
        content = response_payload.get("output_text", "")

    if not isinstance(content, str) or not content.strip():
        raise ValueError("AI response did not include text content.")

    match = re.search(r"\{.*\}", content, flags=re.DOTALL)
    return json.loads(match.group(0) if match else content)


def parse_ai_cards(payload):
    if isinstance(payload, dict) and isinstance(payload.get("cards"), list):
        return payload["cards"]
    raise ValueError("AI response did not include a cards list.")


def generate_ai_cards(course, chunks, count, language="en", strict_retry=False):
    if not settings.AI_API_KEY:
        return fallback_cards(chunks, count, language)

    language = normalize_language(language)
    teacher_guidance = collect_teacher_guidance(course)
    instructions = (
        "Generate study flashcards from the course context only. Return strict JSON "
        f"with a cards array containing exactly {count} cards. Each card must have front "
        "and back strings. Keep cards concise. "
        f"Write every card entirely in {language_name(language)}, regardless of the source "
        "documents' languages. Preserve teacher-entered course, subject, person, and file "
        "names exactly as supplied. Follow the teacher's Digital Twin guidance for wording "
        "and explanation style, but use only the course context for factual content. The "
        "selected output language and course-only factual grounding rules override any "
        "conflicting Digital Twin instruction."
        f"{UNTRUSTED_REFERENCE_RULES}"
    )
    if strict_retry:
        instructions += (
            " This is a language-correction retry. Translate every explanatory word on both "
            "the front and back into the requested language. Do not copy source-language "
            "sentences verbatim. Keep only proper names and file names unchanged."
        )
    localized_course_title = localize_curriculum_name(course.title, language)
    prompt = (
        f"Course: {localized_course_title}\n"
        f"Card count: {count}\n\n"
        f"{untrusted_block('course_context', build_context(chunks))}\n\n"
        f"{untrusted_block('teacher_guidance', teacher_guidance)}"
    )
    response = requests.post(
        f"{settings.AI_BASE_URL}/chat/completions",
        headers={
            "Authorization": f"Bearer {settings.AI_API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": settings.AI_SITE_URL,
            "X-OpenRouter-Title": settings.AI_APP_NAME,
        },
        json={
            "model": settings.AI_MODEL,
            "messages": [
                {"role": "system", "content": instructions},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
        },
        timeout=settings.AI_REQUEST_TIMEOUT,
    )
    if not response.ok:
        logger.warning("Flashcard generation failed with status %s.", response.status_code)
        response.raise_for_status()
    return parse_ai_cards(extract_json_payload(response.json()))


def normalize_cards(raw_cards, chunks, count, language="en"):
    fallback = fallback_cards(chunks, count, language)
    normalized = []
    for index in range(count):
        raw_card = raw_cards[index] if index < len(raw_cards) else fallback[index]
        front = str(raw_card.get("front") or fallback[index]["front"]).strip()
        back = str(raw_card.get("back") or fallback[index]["back"]).strip()
        normalized.append({"front": front, "back": back})
    return normalized


def cards_match_language(cards, language):
    values = [
        value
        for card in cards
        for value in (card["front"], card["back"])
        if len(re.findall(r"[^\W\d_]", value, flags=re.UNICODE)) > 6
    ]
    return bool(values) and all(text_matches_language(value, language) for value in values)


def generate_flashcard_set_for_course(
    student,
    course,
    count=DEFAULT_CARD_COUNT,
    language="en",
):
    language = normalize_language(language)
    generation_number = FlashcardSet.objects.filter(course=course, student=student).count()
    chunks = get_course_chunks(course, seed=generation_number)
    if not chunks:
        raise ValueError(
            localized_text(
                language,
                "No processed course resources are available yet.",
                "لا توجد مصادر مقرّر تمت معالجتها بعد.",
            )
        )

    try:
        raw_cards = generate_ai_cards(course, chunks, count, language)
    except (requests.RequestException, ValueError, json.JSONDecodeError) as exc:
        logger.warning("Using fallback flashcard generation: %s", exc)
        raw_cards = fallback_cards(chunks, count, language)

    cards = normalize_cards(raw_cards, chunks, count, language)
    if not cards_match_language(cards, language) and settings.AI_API_KEY:
        logger.warning(
            "Retrying flashcard generation because the first result did not fully match %s.",
            language,
        )
        try:
            retry_cards = generate_ai_cards(
                course,
                chunks,
                count,
                language,
                strict_retry=True,
            )
            cards = normalize_cards(retry_cards, chunks, count, language)
        except (requests.RequestException, ValueError, json.JSONDecodeError) as exc:
            logger.warning("Flashcard language-correction retry failed: %s", exc)

    if not cards_match_language(cards, language):
        raise ValueError(
            localized_text(
                language,
                "The flashcards could not be generated in your selected language. Please try again.",
                "تعذّر إنشاء البطاقات التعليمية باللغة العربية. يرجى المحاولة مرة أخرى.",
            )
        )
    localized_course_title = localize_curriculum_name(course.title, language)
    card_set = FlashcardSet.objects.create(
        course=course,
        student=student,
        title=localized_text(
            language,
            f"{localized_course_title} Flashcards",
            f"{localized_course_title} - بطاقات تعليمية",
        ),
    )
    Flashcard.objects.bulk_create(
        [
            Flashcard(
                set=card_set,
                front=card["front"],
                back=card["back"],
            )
            for card in cards
        ]
    )
    return card_set
