"""Validation et stockage temporaire borné des CV transmis à l'API."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import UploadFile

from ematching.api.exceptions import CVUploadError

MAX_CV_FILE_SIZE = 5 * 1024 * 1024
READ_CHUNK_SIZE = 64 * 1024

ALLOWED_CV_TYPES = {
    ".pdf": ("application/pdf", (b"%PDF-",)),
    ".docx": (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"),
    ),
}


def _validate_metadata(upload: UploadFile) -> tuple[str, tuple[bytes, ...]]:
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in ALLOWED_CV_TYPES:
        raise CVUploadError(
            "Format de CV non pris en charge : utilisez un fichier PDF ou DOCX.",
            status_code=415,
        )
    expected_type, signatures = ALLOWED_CV_TYPES[suffix]
    if upload.content_type != expected_type:
        raise CVUploadError(
            "Le type MIME du fichier ne correspond pas à son format.",
            status_code=415,
        )
    return suffix, signatures


@contextmanager
def temporary_cv(upload: UploadFile) -> Iterator[Path]:
    """Copie un upload validé vers un fichier supprimé dans tous les cas."""
    suffix, signatures = _validate_metadata(upload)
    temporary_path: Path | None = None
    try:
        with NamedTemporaryFile(delete=False, suffix=suffix) as temporary_file:
            temporary_path = Path(temporary_file.name)
            total_size = 0
            first_bytes = b""
            while chunk := upload.file.read(READ_CHUNK_SIZE):
                if not first_bytes:
                    first_bytes = chunk[:5]
                total_size += len(chunk)
                if total_size > MAX_CV_FILE_SIZE:
                    raise CVUploadError(
                        "Le fichier CV dépasse la taille maximale de 5 Mio.",
                        status_code=413,
                    )
                temporary_file.write(chunk)

        if not first_bytes or not any(
            first_bytes.startswith(signature) for signature in signatures
        ):
            raise CVUploadError(
                "Le contenu du fichier ne correspond pas à un PDF ou DOCX valide.",
                status_code=422,
            )
        yield temporary_path
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
