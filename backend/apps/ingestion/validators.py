import hashlib
import os
from pathlib import Path
from django.conf import settings
from rest_framework.exceptions import ValidationError
from .models import UploadedFile

ALLOWED_EXTENSIONS: dict[str, str] = {
    ".csv": UploadedFile.FileType.CSV,
    ".xlsx": UploadedFile.FileType.XLSX,
    ".xls": UploadedFile.FileType.XLS,
    ".pdf": UploadedFile.FileType.PDF,
    ".docx": UploadedFile.FileType.DOCX,
    ".txt": UploadedFile.FileType.TXT,
}

BLOCKED_MAGIC_PREFIXES = (
    b"MZ",        # Windows PE executable
    b"\x7fELF",   # Linux ELF binary
    b"#!",        # Shell / script shebang
    b"\xca\xfe\xba\xbe",  # Mach-O / Java class
)


def validate_uploaded_file(uploaded_file) -> tuple[str, str, str]:
    """Validate extension, size, and file magic signature without executing content.

    Returns (file_type, safe_filename, sha256_hash).
    """
    raw_name = os.path.basename(getattr(uploaded_file, "name", "") or "upload.txt")
    ext = Path(raw_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationError(
            f"Unsupported file extension '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}."
        )

    size = getattr(uploaded_file, "size", 0)
    if size <= 0:
        raise ValidationError(f"Uploaded file '{raw_name}' is empty.")
    if size > settings.MAX_UPLOAD_SIZE_BYTES:
        raise ValidationError(
            f"File '{raw_name}' exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB."
        )

    uploaded_file.seek(0)
    header = uploaded_file.read(16)
    for prefix in BLOCKED_MAGIC_PREFIXES:
        if header.startswith(prefix):
            raise ValidationError(f"File '{raw_name}' rejected by security signature check.")

    file_type = ALLOWED_EXTENSIONS[ext]
    if file_type == UploadedFile.FileType.PDF and not header.startswith(b"%PDF"):
        raise ValidationError(f"File '{raw_name}' does not have a valid PDF signature.")
    if file_type in (UploadedFile.FileType.DOCX, UploadedFile.FileType.XLSX) and not header.startswith(b"PK\x03\x04"):
        raise ValidationError(f"File '{raw_name}' does not have a valid Office Open XML signature.")
    if file_type == UploadedFile.FileType.XLS and not header.startswith(b"\xd0\xcf\x11\xe0"):
        raise ValidationError(f"File '{raw_name}' does not have a valid XLS OLE2 signature.")

    uploaded_file.seek(0)
    hasher = hashlib.sha256()
    for chunk in uploaded_file.chunks() if hasattr(uploaded_file, "chunks") else [uploaded_file.read()]:
        hasher.update(chunk)
    uploaded_file.seek(0)
    return file_type, raw_name, hasher.hexdigest()
