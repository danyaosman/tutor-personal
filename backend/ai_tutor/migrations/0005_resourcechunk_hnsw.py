from django.contrib.postgres.operations import AddIndexConcurrently
from django.db import migrations
from pgvector.django import HnswIndex


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("ai_tutor", "0004_resourcechunk_embedding"),
    ]

    operations = [
        AddIndexConcurrently(
            model_name="resourcechunk",
            index=HnswIndex(
                name="resource_chunk_hnsw",
                fields=["embedding"],
                m=16,
                ef_construction=64,
                opclasses=["vector_cosine_ops"],
            ),
        ),
    ]
