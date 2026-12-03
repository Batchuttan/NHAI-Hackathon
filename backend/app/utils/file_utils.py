import hashlib
import io
import re
import uuid
import zipfile
from pathlib import Path
from typing import Set

ALLOWED_EXTENSIONS: Set[str] = {
    ".pdf",
    ".docx",
    ".xlsx",
    ".xls",
    ".csv",
    ".png",
    ".jpg",
    ".jpeg",
    ".txt",
}

DANGEROUS_FILENAME_CHARS = re.compile(r"[^A-Za-z0-9._-]")
OLE2_MAGIC = b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xFF\xD8\xFF"
ZIP_MAGIC = b"PK\x03\x04"
ZIP_EMPTY_MAGIC = b"PK\x05\x06"


class FileValidationError(ValueError):
    """Raised when an uploaded file fails extension, signature, size, or integrity checks."""


def sanitize_filename(filename: str) -> str:
    """Strip path components and unsafe characters from an uploaded filename."""
    base = Path(filename).name
    cleaned = DANGEROUS_FILENAME_CHARS.sub("_", base).strip("._")
    if not cleaned:
        cleaned = f"document_{uuid.uuid4().hex[:8]}"
    return cleaned[:180]


def validate_extension(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise FileValidationError(
            f"Unsupported file extension '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
        )
    return ext


def validate_file_signature(
    raw_bytes: bytes,
    ext: str,
    max_uncompressed_bytes: int = 250 * 1024 * 1024,
) -> None:
    """
    Validate actual file header/magic bytes, container structure, and decompression-bomb limits
    instead of trusting the filename extension alone.
    """
    if not raw_bytes:
        raise FileValidationError("Uploaded file is empty (0 bytes).")

    ext = ext.lower()
    head = raw_bytes[:1024]

    if ext == ".pdf":
        if b"%PDF-" not in head:
            raise FileValidationError("Invalid PDF signature: file header does not start with %PDF-.")
        return

    if ext == ".png":
        if not raw_bytes.startswith(PNG_MAGIC):
            raise FileValidationError("Invalid PNG signature: file does not match PNG magic bytes.")
        return

    if ext in {".jpg", ".jpeg"}:
        if not raw_bytes.startswith(JPEG_MAGIC):
            raise FileValidationError("Invalid JPEG signature: file does not match JPEG magic bytes.")
        return

    if ext == ".xls":
        if raw_bytes.startswith(ZIP_MAGIC):
            raise FileValidationError(
                "File has .xls extension but uses modern .xlsx ZIP format; please rename to .xlsx or upload valid BIFF .xls."
            )
        if not raw_bytes.startswith(OLE2_MAGIC):
            raise FileValidationError("Invalid legacy .xls signature: expected OLE2 compound document header.")
        return

    if ext in {".docx", ".xlsx"}:
        # Password-protected Office documents are wrapped in an OLE2 EncryptedPackage container
        if raw_bytes.startswith(OLE2_MAGIC):
            raise FileValidationError(
                f"Password-protected or encrypted {ext} files are not supported. Remove protection and re-upload."
            )
        if not (raw_bytes.startswith(ZIP_MAGIC) or raw_bytes.startswith(ZIP_EMPTY_MAGIC)):
            raise FileValidationError(f"Invalid {ext} file signature: corrupted or non-Office container.")

        try:
            with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                infos = zf.infolist()
                if len(infos) > 5000:
                    raise FileValidationError(f"Archive contains too many entries ({len(infos)}), rejected for safety.")
                total_uncompressed = sum(info.file_size for info in infos)
                if total_uncompressed > max_uncompressed_bytes:
                    raise FileValidationError(
                        "Archive uncompressed size exceeds safety limit (potential decompression bomb)."
                    )
                compressed_total = max(1, sum(info.compress_size for info in infos))
                if total_uncompressed / compressed_total > 120 and total_uncompressed > 10 * 1024 * 1024:
                    raise FileValidationError("Suspicious compression ratio detected in Office container.")

                names = set(zf.namelist())
                if ext == ".docx" and "word/document.xml" not in names:
                    raise FileValidationError("Corrupted or invalid .docx file: missing word/document.xml.")
                if ext == ".xlsx" and "xl/workbook.xml" not in names:
                    raise FileValidationError("Corrupted or invalid .xlsx file: missing xl/workbook.xml.")
        except zipfile.BadZipFile as exc:
            raise FileValidationError(f"Corrupted {ext} archive: {exc}") from exc
        return

    if ext in {".csv", ".txt"}:
        if b"\x00" in raw_bytes[:8192]:
            raise FileValidationError(f"Binary content detected inside {ext} upload.")
        try:
            raw_bytes[:8192].decode("utf-8")
        except UnicodeDecodeError:
            # Allow latin-1 fallback for CSVs exported from legacy Excel, reject if mostly control chars
            sample = raw_bytes[:2048].decode("latin-1", errors="ignore")
            non_printable = sum(1 for ch in sample if ord(ch) < 32 and ch not in "\r\n\t")
            if non_printable > max(10, len(sample) * 0.1):
                raise FileValidationError(f"Unreadable binary/corrupted content in {ext} file.")


def safe_storage_path(storage_root: Path, project_id: str, stored_name: str) -> Path:
    """Resolve destination path securely inside storage_root, preventing path traversal."""
    root = storage_root.resolve()
    project_dir = (root / "uploads" / sanitize_filename(project_id)).resolve()
    if root not in project_dir.parents:
        raise ValueError("Invalid storage directory resolution")
    project_dir.mkdir(parents=True, exist_ok=True)
    target = (project_dir / sanitize_filename(stored_name)).resolve()
    if project_dir not in target.parents:
        raise ValueError("Path traversal detected in stored filename")
    return target


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
