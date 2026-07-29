from collections import defaultdict

from django.db.models import Count, Q

from ai_tutor.models import ResourceChunk
from courses.models import CourseResource


def sample_course_chunks(course, *, limit, seed=0):
    """Select evenly distributed chunks across every completed course resource."""
    resources = list(
        CourseResource.objects.filter(
            course=course,
            processing_status="completed",
            is_style_example=False,
        )
        .annotate(chunk_count=Count("chunks"))
        .filter(chunk_count__gt=0)
        .order_by("id")
    )
    if not resources or limit <= 0:
        return []

    allocations = defaultdict(int)
    remaining = min(limit, sum(resource.chunk_count for resource in resources))
    while remaining:
        allocated_this_round = False
        for resource in resources:
            if allocations[resource.id] >= resource.chunk_count:
                continue
            allocations[resource.id] += 1
            remaining -= 1
            allocated_this_round = True
            if remaining == 0:
                break
        if not allocated_this_round:
            break

    requested_positions = {}
    chunk_filter = Q()
    for resource in resources:
        allocation = allocations[resource.id]
        if not allocation:
            continue
        rotation = seed % resource.chunk_count
        positions = {
            (
                ((2 * index + 1) * resource.chunk_count) // (2 * allocation)
                + rotation
            )
            % resource.chunk_count
            for index in range(allocation)
        }
        requested_positions[resource.id] = positions
        chunk_filter |= Q(resource_id=resource.id, chunk_index__in=positions)

    chunks = list(
        ResourceChunk.objects.filter(chunk_filter)
        .select_related("resource")
        .order_by("resource_id", "chunk_index")
    )
    grouped = defaultdict(list)
    for chunk in chunks:
        grouped[chunk.resource_id].append(chunk)

    balanced = []
    while len(balanced) < limit and any(grouped.values()):
        for resource in resources:
            resource_chunks = grouped[resource.id]
            if resource_chunks and len(balanced) < limit:
                balanced.append(resource_chunks.pop(0))
    return balanced
