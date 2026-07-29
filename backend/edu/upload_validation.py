from pathlib import Path

from rest_framework import serializers


def validate_pdf_or_txt(uploaded_file, *, max_bytes, size_label):
    """Validate the actual file header without reading a large upload into memory."""
    extension = Path(uploaded_file.name).suffix.lower()
    if extension not in {".pdf", ".txt"}:
        raise serializers.ValidationError("Please choose a PDF or TXT file.")
    if uploaded_file.size == 0:
        raise serializers.ValidationError("This file is empty. Please choose another file.")
    if uploaded_file.size > max_bytes:
        raise serializers.ValidationError(f"{size_label} must be {max_bytes // (1024 ** 2)} MB or smaller.")

    original_position = uploaded_file.tell()
    sample = uploaded_file.read(8192)
    uploaded_file.seek(original_position)

    if extension == ".pdf" and not sample.startswith(b"%PDF-"):
        raise serializers.ValidationError(
            "This doesn’t appear to be a valid PDF. Please check the file and try again."
        )
    if extension == ".txt" and b"\x00" in sample:
        raise serializers.ValidationError(
            "This doesn’t appear to be a readable TXT file. Please choose a plain-text file."
        )
    return uploaded_file
