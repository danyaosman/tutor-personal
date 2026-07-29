import logging
from ai_tutor.models import ResourceChunk

from llama_index.core.node_parser import SentenceSplitter
from .pdf_service import PDFExtractionError, extract_pdf_pages, extract_resource_pages
from .embedding_service import EmbeddingService, EmbeddingUnavailableError


CHUNK_SIZE = 1024
CHUNK_OVERLAP = 150
splitter = SentenceSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
)
logger = logging.getLogger(__name__)


class ResourceProcessingError(Exception):
    """Raised when an uploaded course resource cannot be prepared for AI use."""


class PermanentResourceProcessingError(ResourceProcessingError):
    """A retry cannot repair the supplied resource."""


class TransientResourceProcessingError(ResourceProcessingError):
    """The resource is valid but a dependency is temporarily unavailable."""


def split_text_into_chunks(text):
    if not text:
        return []
    try:
        return splitter.split_text(text)
    except Exception:
        return[text]


def save_resource_chunks(resource, page_texts, progress_callback=None):
    ResourceChunk.objects.filter(resource=resource).delete()

    chunk_data = []
    chunk_index = 0

    for page_text in page_texts:
        for chunk_text in split_text_into_chunks(page_text.content):
            chunk_data.append(
                {
                    "chunk_index": chunk_index,
                    "content": chunk_text,
                    "page_number": page_text.page_number,
                }
            )
            chunk_index += 1

    if not chunk_data:
        raise PermanentResourceProcessingError(
            "No readable text was found. Image-only PDFs are not supported in the MVP."
        )

    if progress_callback:
        progress_callback(45, "Creating searchable chunks")

    texts = [item["content"] for item in chunk_data]

    embeddings = []
    embedding_batch_size = 32
    for batch_start in range(0, len(texts), embedding_batch_size):
        embeddings.extend(
            EmbeddingService.embed_chunks(
                texts[batch_start : batch_start + embedding_batch_size]
            )
        )
        if progress_callback:
            completed = min(batch_start + embedding_batch_size, len(texts))
            progress = 50 + round((completed / len(texts)) * 40)
            progress_callback(progress, "Generating AI search embeddings")

    chunks = []

    for item, embedding in zip(chunk_data, embeddings):
        chunks.append(
            ResourceChunk(
                resource=resource,
                chunk_index=item["chunk_index"],
                content=item["content"],
                page_number=item["page_number"],
                embedding=embedding,
            )
        )

    ResourceChunk.objects.bulk_create(chunks, batch_size=100)
    if progress_callback:
        progress_callback(95, "Saving searchable course content")

    return len(chunks)


def process_course_resource(resource, progress_callback=None):
    resource.processing_status = "processing"
    resource.save(update_fields=["processing_status"])

    try:
        if progress_callback:
            progress_callback(10, "Reading the uploaded file")
        if resource.file.name.lower().endswith(".pdf"):
            page_texts = extract_pdf_pages(resource.file.path)
        else:
            page_texts = extract_resource_pages(resource.file.path)
        if progress_callback:
            progress_callback(35, "Preparing extracted text")
        chunk_count = save_resource_chunks(
            resource,
            page_texts,
            progress_callback=progress_callback,
        )
    except ResourceProcessingError:
        resource.processing_status = "failed"
        resource.save(update_fields=["processing_status"])
        raise
    except PDFExtractionError as exc:
        resource.processing_status = "failed"
        resource.save(update_fields=["processing_status"])
        if "No readable text" in str(exc):
            raise PermanentResourceProcessingError(
                "We couldn't find readable text in this file. If it is a scanned PDF, "
                "upload a searchable PDF or a TXT version instead."
            ) from exc
        raise PermanentResourceProcessingError(
            "We couldn't read this file. It may be damaged or password-protected. "
            "Please check the file and try again."
        ) from exc
    except EmbeddingUnavailableError as exc:
        resource.processing_status = "failed"
        resource.save(update_fields=["processing_status"])
        raise TransientResourceProcessingError(
            "We couldn't prepare this resource right now. Please try again in a moment."
        ) from exc
    except Exception as exc:
        logger.exception("Course resource processing failed.")
        resource.processing_status = "failed"
        resource.save(update_fields=["processing_status"])
        raise PermanentResourceProcessingError(
            "We couldn't prepare this file. Please check that it is a valid PDF or TXT file "
            "and try again."
        ) from exc

    resource.processing_status = "completed"
    resource.save(update_fields=["processing_status"])
    return chunk_count
