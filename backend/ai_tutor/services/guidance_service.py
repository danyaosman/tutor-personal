from analytics.models import TeachingStyleExample, TeachingStyleResource
from ai_tutor.models import ResourceChunk


MAX_GUIDANCE_EXCERPT_CHARS = 700


def collect_teacher_guidance(course):
    teacher_profile = getattr(course.teacher, "teacher_profile", None)
    guidance_parts = [f"Subject grade: Grade {course.subject.grade_level}"]

    if teacher_profile:
        if teacher_profile.ai_instructions:
            guidance_parts.append(
                f"Teacher AI instructions: {teacher_profile.ai_instructions.strip()}"
            )
        if teacher_profile.teaching_style_summary:
            guidance_parts.append(
                f"Teaching style summary: {teacher_profile.teaching_style_summary.strip()}"
            )

    global_examples = TeachingStyleExample.objects.filter(
        teacher=course.teacher,
        course__isnull=True,
    ).order_by("-id")[:3]
    course_examples = TeachingStyleExample.objects.filter(
        teacher=course.teacher,
        course=course,
    ).order_by("-id")[:3]

    for scope, examples in (
        ("Global", global_examples),
        ("Course-specific", course_examples),
    ):
        for index, example in enumerate(examples, start=1):
            guidance_parts.append(
                f"{scope} teaching example {index}: "
                f"{example.example_text[:MAX_GUIDANCE_EXCERPT_CHARS].strip()}"
            )

    global_resources = TeachingStyleResource.objects.filter(
        teacher=course.teacher,
        processing_status="completed",
    ).order_by("-id")[:5]
    for index, resource in enumerate(global_resources, start=1):
        excerpt = resource.extracted_text[:MAX_GUIDANCE_EXCERPT_CHARS].strip()
        if excerpt:
            guidance_parts.append(
                f"Global style file {index} ({resource.file_name}): {excerpt}"
            )

    course_style_chunks = (
        ResourceChunk.objects.filter(
            resource__course=course,
            resource__is_style_example=True,
            resource__processing_status="completed",
        )
        .select_related("resource")
        .order_by("resource_id", "chunk_index")[:5]
    )
    for index, chunk in enumerate(course_style_chunks, start=1):
        guidance_parts.append(
            f"Course style file {index} ({chunk.resource.file_name}): "
            f"{chunk.content[:MAX_GUIDANCE_EXCERPT_CHARS].strip()}"
        )

    return "\n".join(part for part in guidance_parts if part.strip())
