import json
import logging
import re
from collections import Counter

import requests
from django.conf import settings

from ai_tutor.services.guidance_service import collect_teacher_guidance
from ai_tutor.services.language_service import (
    language_name,
    localize_curriculum_name,
    localized_text,
    normalize_language,
    option_keys,
    text_matches_language,
)
from ai_tutor.services.prompt_security import (
    UNTRUSTED_REFERENCE_RULES,
    untrusted_block,
)
from ai_tutor.services.retrieval_service import RetrievalService
from ai_tutor.services.resource_sampling import sample_course_chunks

from .models import (
    Quiz,
    QuizAnswer,
    QuizQuestion,
    QuizQuestionRubric,
    TeacherGradingCalibration,
)

DEFAULT_QUESTION_COUNT = 5
FREE_TEXT_QUESTION_COUNT = 1
TEACHER_GRADING_EXAMPLE_LIMIT = 10
MAX_CONTEXT_CHARS = 5000
logger = logging.getLogger(__name__)


def get_course_chunks(course, limit=8, seed=0):
    return sample_course_chunks(course, limit=limit, seed=seed)


def sentence_from_text(text):
    normalized = " ".join(text.split())
    sentences = re.split(r"(?<=[.!?])\s+", normalized)
    for sentence in sentences:
        if len(sentence) >= 40:
            return sentence[:260]
    return normalized[:260]


def distinct_source_facts(chunks):
    facts = []
    seen = set()
    for chunk in chunks:
        normalized = " ".join(chunk.content.split())
        candidates = re.split(r"(?<=[.!?])\s+|;\s+|\n+", normalized)
        for candidate in candidates:
            candidate = candidate.strip()
            fingerprint = normalize_text(candidate)
            if len(candidate) < 25 or fingerprint in seen:
                continue
            seen.add(fingerprint)
            facts.append((candidate[:260], chunk))
    return facts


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


def parse_ai_questions(payload):
    if isinstance(payload, dict) and isinstance(payload.get("questions"), list):
        return payload["questions"]
    raise ValueError("AI response did not include a questions list.")


def fallback_multiple_choice_questions(chunks, count=DEFAULT_QUESTION_COUNT, language="en"):
    if not chunks:
        raise ValueError("No processed course resources are available yet.")

    language = normalize_language(language)
    keys = option_keys(language)
    facts = distinct_source_facts(chunks)
    questions = []
    for index in range(count):
        if facts:
            source_sentence, chunk = facts[index % len(facts)]
        else:
            chunk = chunks[index % len(chunks)]
            source_sentence = sentence_from_text(chunk.content)
        page = localized_text(
            language,
            f"page {chunk.page_number}" if chunk.page_number else "the course material",
            f"الصفحة {chunk.page_number}" if chunk.page_number else "مادة المقرّر",
        )
        focus = " ".join(source_sentence.split()[:8])
        questions.append(
            {
                "question_type": "multiple_choice",
                "question_text": localized_text(
                    language,
                    f'Which statement best explains the course idea "{focus}..." '
                    f"from {chunk.resource.file_name}, {page}?",
                    f'أي عبارة تشرح بصورة أفضل الفكرة "{focus}..." الواردة في '
                    f"{chunk.resource.file_name}، {page}؟",
                ),
                "options": [
                    {"key": keys[0], "text": source_sentence},
                    {
                        "key": keys[1],
                        "text": localized_text(
                            language,
                            "The resource says this topic is unrelated to the course.",
                            "يذكر المصدر أن هذا الموضوع غير مرتبط بالمقرّر.",
                        ),
                    },
                    {
                        "key": keys[2],
                        "text": localized_text(
                            language,
                            "The resource says students should skip this topic.",
                            "يذكر المصدر أنه ينبغي للطلاب تجاوز هذا الموضوع.",
                        ),
                    },
                    {
                        "key": keys[3],
                        "text": localized_text(
                            language,
                            "The resource gives no useful information about this topic.",
                            "لا يقدّم المصدر معلومات مفيدة عن هذا الموضوع.",
                        ),
                    },
                ],
                "correct_option": keys[0],
                "explanation": localized_text(
                    language,
                    f"This answer comes from {chunk.resource.file_name}, {page}.",
                    f"تستند هذه الإجابة إلى {chunk.resource.file_name}، {page}.",
                ),
            }
        )
    return questions


def fallback_free_text_questions(chunks, count=DEFAULT_QUESTION_COUNT, language="en"):
    if not chunks:
        raise ValueError("No processed course resources are available yet.")

    language = normalize_language(language)
    questions = []
    for index in range(count):
        chunk = chunks[index % len(chunks)]
        source_sentence = sentence_from_text(chunk.content)
        page = localized_text(
            language,
            f"page {chunk.page_number}" if chunk.page_number else "the course material",
            f"الصفحة {chunk.page_number}" if chunk.page_number else "مادة المقرّر",
        )
        questions.append(
            {
                "question_type": "free_text",
                "question_text": localized_text(
                    language,
                    f"Explain the main idea supported by {chunk.resource.file_name}, {page}.",
                    f"اشرح الفكرة الأساسية التي يدعمها {chunk.resource.file_name}، {page}.",
                ),
                "expected_answer": source_sentence,
                "rubric": {
                    "instructions": localized_text(
                        language,
                        "Score the answer for accuracy, completeness, and clarity.",
                        "قيّم الإجابة من حيث الدقة والاكتمال والوضوح.",
                    ),
                    "max_score": 100,
                    "criteria": [
                        {
                            "name": localized_text(language, "Accuracy", "الدقة"),
                            "description": localized_text(
                                language,
                                "Matches the core idea from the source material.",
                                "تطابق الفكرة الأساسية الواردة في المصدر.",
                            ),
                            "max_points": 40,
                        },
                        {
                            "name": localized_text(language, "Completeness", "الاكتمال"),
                            "description": localized_text(
                                language,
                                "Covers the main supporting details.",
                                "تغطي التفاصيل الداعمة الرئيسية.",
                            ),
                            "max_points": 35,
                        },
                        {
                            "name": localized_text(language, "Clarity", "الوضوح"),
                            "description": localized_text(
                                language,
                                "Uses clear, organized explanation.",
                                "تقدّم شرحاً واضحاً ومنظماً.",
                            ),
                            "max_points": 25,
                        },
                    ],
                },
            }
        )
    return questions


def normalize_multiple_choice_questions(raw_questions, chunks, count, language="en"):
    language = normalize_language(language)
    target_keys = option_keys(language)
    fallback = fallback_multiple_choice_questions(chunks, count, language)
    normalized = []
    for index in range(count):
        raw_question = raw_questions[index] if index < len(raw_questions) else fallback[index]
        options = raw_question.get("options") or fallback[index]["options"]
        if isinstance(options, dict):
            options = [{"key": key, "text": value} for key, value in options.items()]
        clean_options = []
        raw_keys = []
        for option_index, option in enumerate(options[:4]):
            raw_keys.append(str(option.get("key", "")).strip())
            clean_options.append(
                {
                    "key": target_keys[option_index],
                    "text": str(option.get("text", "")).strip(),
                }
            )
        if len(clean_options) < 4 or any(not option["text"] for option in clean_options):
            clean_options = fallback[index]["options"]
            raw_keys = list(target_keys)
        raw_correct = str(raw_question.get("correct_option", "")).strip()
        correct_index = next(
            (
                option_index
                for option_index, raw_key in enumerate(raw_keys)
                if raw_key.upper() == raw_correct.upper()
            ),
            0,
        )
        normalized.append(
            {
                "question_type": "multiple_choice",
                "question_text": str(
                    raw_question.get("question_text") or fallback[index]["question_text"]
                ).strip(),
                "options": clean_options,
                "correct_option": target_keys[correct_index],
                "explanation": str(
                    raw_question.get("explanation") or fallback[index]["explanation"]
                ).strip(),
            }
        )
    return normalized


def normalize_free_text_questions(raw_questions, chunks, count, language="en"):
    fallback = fallback_free_text_questions(chunks, count, language)
    normalized = []
    for index in range(count):
        raw_question = raw_questions[index] if index < len(raw_questions) else fallback[index]
        rubric = raw_question.get("rubric") or fallback[index]["rubric"]
        criteria = rubric.get("criteria")
        if not isinstance(criteria, list) or not criteria:
            criteria = fallback[index]["rubric"]["criteria"]

        normalized.append(
            {
                "question_type": "free_text",
                "question_text": str(
                    raw_question.get("question_text") or fallback[index]["question_text"]
                ).strip(),
                "expected_answer": str(
                    raw_question.get("expected_answer") or fallback[index]["expected_answer"]
                ).strip(),
                "rubric": {
                    "instructions": str(
                        rubric.get("instructions") or fallback[index]["rubric"]["instructions"]
                    ).strip(),
                    "max_score": int(rubric.get("max_score") or fallback[index]["rubric"]["max_score"]),
                    "criteria": [
                        {
                            "name": str(item.get("name", "")).strip(),
                            "description": str(item.get("description", "")).strip(),
                            "max_points": int(item.get("max_points", 0)),
                        }
                        for item in criteria
                        if str(item.get("name", "")).strip()
                    ],
                },
            }
        )

        if not normalized[-1]["rubric"]["criteria"]:
            normalized[-1]["rubric"]["criteria"] = fallback[index]["rubric"]["criteria"]
    return normalized


def fallback_mixed_questions(chunks, language="en"):
    facts = distinct_source_facts(chunks)
    if len(facts) < DEFAULT_QUESTION_COUNT:
        raise ValueError(
            localized_text(
                language,
                "The course resources do not contain five distinct concepts for a non-repeating quiz.",
                "لا تحتوي مصادر المقرّر على خمسة مفاهيم مختلفة تكفي لإنشاء اختبار بلا تكرار.",
            )
        )
    multiple_choice_questions = fallback_multiple_choice_questions(
        chunks,
        DEFAULT_QUESTION_COUNT - FREE_TEXT_QUESTION_COUNT,
        language,
    )
    complementary_facts = facts[
        DEFAULT_QUESTION_COUNT - FREE_TEXT_QUESTION_COUNT :
        DEFAULT_QUESTION_COUNT + 2
    ]
    if not complementary_facts:
        complementary_facts = facts[:3]
    source_ideas = [fact for fact, _chunk in complementary_facts]

    expected_answer = " ".join(source_ideas)[:900]
    if not expected_answer:
        expected_answer = sentence_from_text(chunks[-1].content)

    free_text_question = fallback_free_text_questions(chunks[-1:], 1, language)[0]
    free_text_question.update(
        {
            "question_text": localized_text(
                language,
                "Using the course material, explain the additional ideas that complete "
                "the understanding assessed by the four multiple-choice questions.",
                "اعتماداً على مادة المقرّر، اشرح الأفكار الإضافية التي تكمل الفهم "
                "الذي تقيسه أسئلة الاختيار من متعدد الأربعة.",
            ),
            "expected_answer": expected_answer,
        }
    )
    return [*multiple_choice_questions, free_text_question]


def generate_ai_mixed_questions(course, chunks, language="en", correction=""):
    if not settings.AI_API_KEY:
        return fallback_mixed_questions(chunks, language)

    language = normalize_language(language)
    target_language = language_name(language)
    keys = "/".join(option_keys(language))
    instructions = (
        "Generate one grounded quiz from the supplied course context only. Return strict "
        "JSON with exactly five items in a questions array. Items 1-4 must be multiple-choice "
        "questions with question_type='multiple_choice', a distinct topic, question_text, "
        f"four options with keys {keys}, correct_option, and explanation. Item 5 must be one "
        "free-text question with question_type='free_text', a distinct topic, question_text, "
        "expected_answer, and a 100-point rubric containing instructions, max_score, and "
        "criteria with name, description, and max_points. No two questions may test the same "
        "fact or concept. The free-text question must complement the four multiple-choice "
        "questions by asking the student to connect or synthesize the material, not restate "
        "any multiple-choice question. Include a short topic value and a source_ids array "
        "on every item using the numbered sources that support it. Keep JSON property names "
        "and question_type values exactly in English for machine parsing. "
        f"Write every user-visible value in {target_language}, regardless of the source "
        "documents' languages. Preserve teacher-entered course, subject, person, and file "
        "names exactly as supplied. The selected output language and course-only factual "
        "grounding rules are mandatory."
        f"{UNTRUSTED_REFERENCE_RULES}"
    )
    localized_course_title = localize_curriculum_name(course.title, language)
    prompt = (
        f"Course: {localized_course_title}\n"
        "Required composition: 4 multiple-choice questions and 1 complementary free-text "
        "question.\n\n"
        f"{untrusted_block('course_context', build_context(chunks))}"
    )
    if correction:
        prompt += (
            "\n\nThe previous response was rejected by validation. Correct these problems "
            f"and return a completely new JSON object: {correction}"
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
        logger.warning("Quiz generation failed with status %s.", response.status_code)
        response.raise_for_status()
    return parse_ai_questions(extract_json_payload(response.json()))


def normalize_mixed_questions(raw_questions, chunks, language="en"):
    multiple_choice_raw = [
        question
        for question in raw_questions
        if question.get("question_type") == "multiple_choice"
    ]
    free_text_raw = [
        question for question in raw_questions if question.get("question_type") == "free_text"
    ]
    if len(multiple_choice_raw) < DEFAULT_QUESTION_COUNT - FREE_TEXT_QUESTION_COUNT:
        multiple_choice_raw = raw_questions[
            : DEFAULT_QUESTION_COUNT - FREE_TEXT_QUESTION_COUNT
        ]
    if not free_text_raw and len(raw_questions) >= DEFAULT_QUESTION_COUNT:
        free_text_raw = raw_questions[
            DEFAULT_QUESTION_COUNT - FREE_TEXT_QUESTION_COUNT : DEFAULT_QUESTION_COUNT
        ]
    multiple_choice_questions = normalize_multiple_choice_questions(
        multiple_choice_raw,
        chunks,
        DEFAULT_QUESTION_COUNT - FREE_TEXT_QUESTION_COUNT,
        language,
    )
    free_text_questions = normalize_free_text_questions(
        free_text_raw,
        chunks[-1:],
        FREE_TEXT_QUESTION_COUNT,
        language,
    )
    return [*multiple_choice_questions, *free_text_questions]


def question_fingerprint(question):
    assessment_text = question["question_text"]
    if question["question_type"] == "free_text":
        assessment_text += f" {question.get('expected_answer', '')}"
    else:
        correct_option = question.get("correct_option", "")
        correct_text = next(
            (
                option.get("text", "")
                for option in question.get("options", [])
                if option.get("key") == correct_option
            ),
            "",
        )
        assessment_text += f" {correct_text}"

    ignored_words = {
        "which",
        "statement",
        "best",
        "supported",
        "course",
        "material",
        "explain",
        "using",
        "question",
        "main",
        "ideas",
    }
    return {
        token
        for token in re.findall(r"\b\w+\b", normalize_text(assessment_text))
        if len(token) > 3 and token not in ignored_words
    }


def has_repeated_questions(questions):
    fingerprints = [question_fingerprint(question) for question in questions]
    for index, current in enumerate(fingerprints):
        for previous in fingerprints[:index]:
            if not current or not previous:
                continue
            overlap = len(current & previous) / max(1, min(len(current), len(previous)))
            if overlap >= 0.75:
                return True
    return False


def questions_match_language(questions, language):
    visible_values = []
    for question in questions:
        visible_values.append(question.get("question_text", ""))
        visible_values.append(question.get("explanation", ""))
        visible_values.append(question.get("expected_answer", ""))
        visible_values.extend(option.get("text", "") for option in question.get("options", []))
        rubric = question.get("rubric") or {}
        visible_values.append(rubric.get("instructions", ""))
        for criterion in rubric.get("criteria", []):
            visible_values.extend(
                [criterion.get("name", ""), criterion.get("description", "")]
            )
    substantive_values = [
        value
        for value in visible_values
        if len(re.findall(r"[^\W\d_]", str(value), flags=re.UNICODE)) > 6
    ]
    return bool(substantive_values) and all(
        text_matches_language(value, language) for value in substantive_values
    )


def build_mixed_questions(course, chunks, language="en"):
    language = normalize_language(language)
    if not settings.AI_API_KEY:
        questions = fallback_mixed_questions(chunks, language)
        if questions_match_language(questions, language):
            return questions
        raise ValueError(
            localized_text(
                language,
                "AI generation is required to translate these course resources.",
                "يلزم تشغيل الذكاء الاصطناعي لترجمة مصادر هذا المقرّر إلى العربية.",
            )
        )

    try:
        correction = ""
        last_error = None
        for attempt_number in range(2):
            try:
                raw_questions = generate_ai_mixed_questions(
                    course,
                    chunks,
                    language,
                    correction=correction,
                )
                questions = normalize_mixed_questions(raw_questions, chunks, language)
                repeated = has_repeated_questions(questions)
                wrong_language = not questions_match_language(questions, language)
                if not repeated and not wrong_language:
                    return questions
                problems = []
                if repeated:
                    problems.append("questions repeat the same concept")
                if wrong_language:
                    problems.append(
                        f"user-visible values are not entirely in {language_name(language)}"
                    )
                correction = "; ".join(problems)
                last_error = ValueError(correction)
            except (requests.RequestException, ValueError, json.JSONDecodeError) as exc:
                last_error = exc
                correction = f"invalid JSON or question schema: {exc}"
            logger.warning(
                "AI quiz generation attempt %s failed validation: %s.",
                attempt_number + 1,
                correction,
            )
        raise last_error or ValueError("AI quiz generation failed validation.")
    except (requests.RequestException, ValueError, json.JSONDecodeError) as exc:
        logger.warning("Using fallback mixed quiz generation: %s", exc)
        fallback = fallback_mixed_questions(chunks, language)
        if questions_match_language(fallback, language):
            return fallback
        raise ValueError(
            localized_text(
                language,
                "The quiz could not be generated in your selected language. Please try again.",
                "تعذّر إنشاء الاختبار باللغة العربية. يرجى المحاولة مرة أخرى.",
            )
        ) from exc


def generate_quiz_for_course(course, student=None, language="en"):
    language = normalize_language(language)
    generation_number = Quiz.objects.filter(course=course, student=student).count()
    chunks = get_course_chunks(course, seed=generation_number)
    if not chunks:
        raise ValueError(
            localized_text(
                language,
                "No processed course resources are available yet.",
                "لا توجد مصادر مقرّر تمت معالجتها بعد.",
            )
        )

    questions = build_mixed_questions(course, chunks, language)

    localized_course_title = localize_curriculum_name(course.title, language)
    quiz = Quiz.objects.create(
        course=course,
        student=student,
        title=localized_text(
            language,
            f"{localized_course_title} Practice Quiz",
            f"{localized_course_title} - اختبار تدريبي",
        ),
        difficulty_level="medium",
    )
    for question in questions:
        quiz_question = QuizQuestion.objects.create(
            quiz=quiz,
            question_type=question["question_type"],
            question_text=question["question_text"],
            options=question.get("options", []),
            correct_option=question.get("correct_option", ""),
            explanation=question.get("explanation", ""),
            expected_answer=question.get("expected_answer", ""),
        )
        if question["question_type"] == "free_text":
            rubric = question["rubric"]
            QuizQuestionRubric.objects.create(
                question=quiz_question,
                instructions=rubric["instructions"],
                max_score=rubric["max_score"],
                criteria=rubric["criteria"],
            )
    return quiz


def normalize_text(value):
    return " ".join(str(value or "").split()).lower()


def keyword_overlap_score(expected_answer, student_answer, max_score):
    expected_tokens = Counter(
        token
        for token in re.findall(r"\b\w+\b", normalize_text(expected_answer))
        if len(token) > 3
    )
    student_tokens = Counter(
        token
        for token in re.findall(r"\b\w+\b", normalize_text(student_answer))
        if len(token) > 3
    )
    if not expected_tokens:
        return min(max_score, 50 if student_answer.strip() else 0)
    if not student_tokens:
        return 0

    matches = sum(min(expected_tokens[token], student_tokens[token]) for token in expected_tokens)
    ratio = matches / max(1, sum(expected_tokens.values()))
    # This is only the offline fallback. Give reasonable credit for concise answers
    # that capture part of the expected idea instead of requiring matching wording.
    softened_ratio = ratio**0.45
    if sum(student_tokens.values()) >= 3 and matches:
        softened_ratio += 0.08
    return max(0, min(max_score, round(softened_ratio * max_score)))


def build_teacher_grading_guidance(course):
    calibrations = list(
        TeacherGradingCalibration.objects.filter(teacher=course.teacher)
        .order_by("-updated_at", "-id")[:TEACHER_GRADING_EXAMPLE_LIMIT]
    )

    examples = []
    for index, calibration in enumerate(calibrations, start=1):
        examples.append(
            "\n".join(
                [
                    f"Correction example {index}:",
                    f"Course: {calibration.course_title}",
                    f"Question: {calibration.question_text[:500]}",
                    f"Student answer: {calibration.student_answer[:700]}",
                    f"Original AI score: {calibration.ai_score if calibration.ai_score is not None else 'not available'}",
                    f"Teacher score: {calibration.teacher_score}",
                    f"Original AI feedback: {calibration.ai_feedback[:500] or 'not available'}",
                    f"Teacher feedback: {calibration.teacher_feedback[:500] or 'No written feedback provided.'}",
                ]
            )
        )

    if not examples:
        reviewed_answers = (
            QuizAnswer.objects.filter(
                attempt__quiz__course__teacher=course.teacher,
                question__question_type="free_text",
                teacher_score__isnull=False,
            )
            .select_related("question", "attempt__quiz__course")
            .order_by("-reviewed_at", "-id")[:TEACHER_GRADING_EXAMPLE_LIMIT]
        )
        for index, answer in enumerate(reviewed_answers, start=1):
            examples.append(
                "\n".join(
                    [
                        f"Correction example {index}:",
                        f"Question: {answer.question.question_text[:500]}",
                        f"Student answer: {answer.written_answer[:700]}",
                        f"Original AI score: {answer.ai_score if answer.ai_score is not None else 'not available'}",
                        f"Teacher score: {answer.teacher_score}",
                        f"Original AI feedback: {answer.ai_feedback[:500] or 'not available'}",
                        f"Teacher feedback: {answer.teacher_feedback[:500] or 'No written feedback provided.'}",
                    ]
                )
            )

    if not examples:
        return ""

    return (
        "Use these prior corrections from this teacher as grading calibration examples. "
        "They may come from any course taught by the teacher. Follow the teacher's scoring "
        "strictness and feedback pattern while still applying the current question's rubric. "
        "Use them only for grading style; never transfer their subject-matter requirements "
        "into the current answer.\n\n"
        + "\n\n".join(examples)
    )


def full_credit_result(rubric, max_score, feedback):
    criterion_scores = {
        str(criterion.get("name", "")).strip() or "Criterion": int(
            criterion.get("max_points", 0)
        )
        for criterion in rubric.criteria or []
    }
    return {
        "score": max_score,
        "criterion_scores": criterion_scores,
        "feedback": feedback,
        "grading_status": "ai_graded",
        "is_correct": True,
    }


def build_review_reference(chunks, language, limit=1):
    references = []
    seen = set()
    for chunk in chunks:
        key = (chunk.resource.file_name, chunk.page_number)
        if key in seen:
            continue
        seen.add(key)
        page = localized_text(
            language,
            f"page {chunk.page_number}" if chunk.page_number else "relevant section",
            f"الصفحة {chunk.page_number}" if chunk.page_number else "القسم ذي الصلة",
        )
        references.append(f"{chunk.resource.file_name} ({page})")
        if len(references) >= limit:
            break
    return "، ".join(references) if language == "ar" else ", ".join(references)


def concise_feedback(value, chunks, language):
    feedback = " ".join(str(value or "").split()).strip()
    if language == "en":
        feedback = re.sub(
            r"^the student correctly identified that\s+",
            "You got this right: ",
            feedback,
            flags=re.IGNORECASE,
        )
        feedback = re.sub(
            r"^the student correctly (explained|stated|noted)\s+",
            r"You \1 ",
            feedback,
            flags=re.IGNORECASE,
        )
        feedback = re.sub(r"\bthe student's\b", "your", feedback, flags=re.IGNORECASE)
        feedback = re.sub(r"\bthe student\b", "you", feedback, flags=re.IGNORECASE)
        feedback = re.sub(
            r",?\s+but (missed|did not mention)\s+",
            "; just add ",
            feedback,
            flags=re.IGNORECASE,
        )
    feedback = re.sub(
        r"^(feedback|key insight|grading feedback)\s*:\s*",
        "",
        feedback,
        flags=re.IGNORECASE,
    )
    sentences = [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?؟])\s+", feedback)
        if sentence.strip()
    ]
    feedback = sentences[0] if sentences else feedback
    if len(feedback) > 220:
        shortened = feedback[:217].rsplit(" ", 1)[0].rstrip()
        feedback = f"{shortened}..."

    reference = build_review_reference(chunks, language)
    if reference and not any(chunk.resource.file_name in feedback for chunk in chunks):
        feedback = (
            f"{feedback} "
            + localized_text(
                language,
                f"If you'd like a quick review, see {reference}.",
                f"ولمراجعة سريعة، راجع {reference}.",
            )
        ).strip()
    if len(feedback) > 320:
        shortened = feedback[:317].rsplit(" ", 1)[0].rstrip()
        feedback = f"{shortened}..."
    return feedback


def grade_free_text_answer(question, student_answer, course, language="en"):
    language = normalize_language(language)
    rubric = getattr(question, "rubric", None)
    if rubric is None:
        raise ValueError("Free-text question is missing a rubric.")

    max_score = rubric.max_score or 100
    expected_answer = question.expected_answer or question.question_text
    try:
        chunks = RetrievalService.retrieve_chunks(
            course,
            f"{question.question_text} {expected_answer}",
        )
    except Exception:
        chunks = []
    if not chunks:
        chunks = get_course_chunks(course)
    teacher_grading_guidance = build_teacher_grading_guidance(course)
    teacher_tone_guidance = collect_teacher_guidance(course)
    expected_tokens = re.findall(r"\b\w+\b", normalize_text(expected_answer))
    student_tokens = re.findall(r"\b\w+\b", normalize_text(student_answer))
    exact_answer = bool(expected_tokens and expected_tokens == student_tokens)

    if exact_answer and not settings.AI_API_KEY:
        reference = build_review_reference(chunks, language)
        feedback = localized_text(
            language,
            "That’s right—you captured the main idea clearly.",
            "إجابتك صحيحة وقد عبّرت عن الفكرة الأساسية بوضوح.",
        )
        if reference:
            feedback += localized_text(
                language,
                f" If you'd like a quick review, see {reference}.",
                f" ولمراجعة سريعة، راجع {reference}.",
            )
        return full_credit_result(
            rubric,
            max_score,
            feedback,
        )

    if settings.AI_API_KEY:
        instructions = (
            "Grade the student's free-text answer using the supplied rubric and teacher "
            "calibration examples. Grade for understanding and meaning, not keyword overlap. "
            "Accept concise answers, paraphrases, simple student language, and valid alternative "
            "explanations. Give full credit when the core idea is correct, even if optional details "
            "from the reference answer are omitted. Minor omissions should usually remain in the "
            "80-95 range; reserve scores below 50 for answers that are mostly incorrect or unrelated. "
            "Do not deduct for grammar, spelling, wording, or brevity unless meaning becomes unclear. "
            "Teacher examples calibrate grading style only and must not add content requirements "
            "from other subjects. Return strict JSON with fully_correct "
            "as a boolean, score, criterion_scores, and feedback. criterion_scores must map "
            "each criterion name to an integer score. Feedback must be one friendly, conversational "
            "sentence of at most 28 words. Speak directly to the learner using 'you' and 'your'; "
            "never say 'the student', 'they', or describe the learner in the third person. Acknowledge "
            "what was understood and, only if needed, give the "
            "single most useful thing to add or correct. Do not mention scores, rubrics, criteria, "
            "grading, or use headings such as 'Feedback' or 'Key insight'. "
            "Use the supplied Digital Twin only to shape the tone and explanation style of feedback. "
            "It must never change the score, rubric interpretation, or factual requirements. "
            f"Write the feedback entirely in {language_name(language)}. The selected output "
            "language and current course/rubric grounding rules are mandatory."
            f"{UNTRUSTED_REFERENCE_RULES}"
        )
        rubric_payload = {
            "instructions": rubric.instructions,
            "max_score": rubric.max_score,
            "criteria": rubric.criteria,
        }
        prompt = "\n\n".join(
            [
                f"Course: {course.title}",
                untrusted_block("question", question.question_text),
                untrusted_block("expected_answer", expected_answer),
                untrusted_block(
                    "rubric",
                    json.dumps(rubric_payload, ensure_ascii=False),
                ),
                untrusted_block("student_answer", student_answer),
                untrusted_block("course_context", build_context(chunks)),
                untrusted_block(
                    "review_references",
                    build_review_reference(chunks, language)
                    or "No page reference available.",
                ),
                untrusted_block(
                    "teacher_grading_calibration",
                    teacher_grading_guidance
                    or "No teacher corrections are available yet.",
                ),
                untrusted_block(
                    "teacher_feedback_style",
                    teacher_tone_guidance,
                ),
            ]
        )

        try:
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
                    "temperature": 0.1,
                },
                timeout=settings.AI_REQUEST_TIMEOUT,
            )
            if response.ok:
                payload = extract_json_payload(response.json())
                fully_correct = payload.get("fully_correct") is True
                raw_criterion_scores = payload.get("criterion_scores") or {}
                if not isinstance(raw_criterion_scores, dict):
                    raw_criterion_scores = {}
                criterion_scores = {}
                all_criteria_full = bool(rubric.criteria)
                criterion_total = 0
                criterion_max_total = 0
                for criterion in rubric.criteria or []:
                    name = str(criterion.get("name", "")).strip() or "Criterion"
                    criterion_max = max(0, int(criterion.get("max_points", 0)))
                    raw_value = raw_criterion_scores.get(name, 0)
                    try:
                        criterion_score = int(raw_value)
                    except (TypeError, ValueError):
                        criterion_score = 0
                    criterion_score = max(0, min(criterion_max, criterion_score))
                    criterion_scores[name] = criterion_score
                    criterion_total += criterion_score
                    criterion_max_total += criterion_max
                    if criterion_score != criterion_max:
                        all_criteria_full = False
                raw_feedback = str(payload.get("feedback", "")).strip()
                if not raw_feedback:
                    raw_feedback = localized_text(
                        language,
                        f"Compare your answer with this key idea: {sentence_from_text(expected_answer)[:220]}.",
                        f"قارن إجابتك بهذه الفكرة الأساسية: {sentence_from_text(expected_answer)[:220]}.",
                    )
                feedback = concise_feedback(raw_feedback, chunks, language)

                if exact_answer or fully_correct or all_criteria_full:
                    return full_credit_result(
                        rubric,
                        max_score,
                        feedback
                        or localized_text(
                            language,
                            "The answer fully satisfies the rubric.",
                            "تستوفي الإجابة معايير التقييم بالكامل.",
                        ),
                    )

                if criterion_max_total > 0:
                    score = round((criterion_total / criterion_max_total) * max_score)
                else:
                    score = int(payload.get("score", 0))
                score = max(0, min(max_score, score))
                return {
                    "score": score,
                    "criterion_scores": criterion_scores,
                    "feedback": feedback,
                    "grading_status": "ai_graded",
                    "is_correct": score >= max_score * 0.5,
                }
            logger.warning("Free-text grading failed with status %s.", response.status_code)
        except (requests.RequestException, ValueError, json.JSONDecodeError) as exc:
            logger.warning("Using fallback free-text grading: %s", exc)

    criterion_scores = {}
    total = 0
    if rubric.criteria:
        per_criterion_total = max(1, len(rubric.criteria))
        overlap_score = keyword_overlap_score(expected_answer, student_answer, max_score)
        for criterion in rubric.criteria:
            criterion_name = str(criterion.get("name", "")).strip() or "Criterion"
            criterion_max = int(criterion.get("max_points", 0))
            criterion_score = round(overlap_score * (criterion_max / max_score)) if max_score else 0
            criterion_scores[criterion_name] = min(criterion_max, max(0, criterion_score))
            total += criterion_scores[criterion_name]
        score = min(max_score, total if total else overlap_score)
    else:
        score = keyword_overlap_score(expected_answer, student_answer, max_score)

    insight = sentence_from_text(expected_answer)[:220]
    if student_answer.strip():
        feedback = localized_text(
            language,
            f"You’ve got part of it; also mention that {insight.rstrip('.')}.",
            f"أجبت عن جزء من الفكرة؛ أضف أيضاً أن {insight.rstrip('.')}.",
        )
    else:
        feedback = localized_text(
            language,
            f"Give it a try—start with this idea: {insight}.",
            f"جرّب الإجابة وابدأ بهذه الفكرة: {insight}.",
        )
    feedback = concise_feedback(feedback, chunks, language)

    return {
        "score": max(0, min(max_score, score)),
        "criterion_scores": criterion_scores,
        "feedback": feedback,
        "grading_status": "ai_graded",
        "is_correct": score >= max_score * 0.5,
    }
