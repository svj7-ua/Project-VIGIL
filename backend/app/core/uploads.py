"""Validation and storage of uploaded files (evidence attachments).

Defence in depth, because an uploaded file comes from the outside even in a local tool
(screenshots, captures and logs often originate on the assessed systems):

* extension allow-list **and** content check (magic bytes / text sanity) that must agree;
* the MIME type is decided here from the content, never taken from the client;
* the size is enforced while streaming, and the partial file is removed on failure;
* the on-disk name is random; the original filename is only metadata (sanitised);
* nothing executable or renderable (html, svg, js, exe...) is on the allow-list.
"""

from __future__ import annotations

import codecs
import hashlib
import secrets
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from app.core.errors import DomainError, ValidationFailedError
from app.shared.enums import EvidenceKind

CHUNK = 64 * 1024
MAX_FILENAME = 255


class FileTooLargeError(DomainError):
    status_code = 413
    code = "attachment.too_large"


@dataclass(frozen=True)
class FileType:
    mime: str
    kind: EvidenceKind
    #: Whether the browser may display it inline (only verified raster images).
    inline: bool = False


PNG = FileType("image/png", EvidenceKind.IMAGE, inline=True)
JPEG = FileType("image/jpeg", EvidenceKind.IMAGE, inline=True)
GIF = FileType("image/gif", EvidenceKind.IMAGE, inline=True)
WEBP = FileType("image/webp", EvidenceKind.IMAGE, inline=True)
PDF = FileType("application/pdf", EvidenceKind.FILE)
ZIP = FileType("application/zip", EvidenceKind.FILE)
PCAP = FileType("application/vnd.tcpdump.pcap", EvidenceKind.FILE)
TEXT = FileType("text/plain", EvidenceKind.FILE)

#: extension -> accepted content type
EXTENSIONS: dict[str, FileType] = {
    ".png": PNG,
    ".jpg": JPEG,
    ".jpeg": JPEG,
    ".gif": GIF,
    ".webp": WEBP,
    ".pdf": PDF,
    ".zip": ZIP,
    ".pcap": PCAP,
    ".pcapng": PCAP,
    ".txt": TEXT,
    ".log": TEXT,
    ".md": TEXT,
    ".csv": TEXT,
    ".json": TEXT,
}

_PCAP_MAGICS = (
    b"\xd4\xc3\xb2\xa1",
    b"\xa1\xb2\xc3\xd4",
    b"\x4d\x3c\xb2\xa1",
    b"\xa1\xb2\x3c\x4d",
    b"\x0a\x0d\x0d\x0a",
)


def sniff(head: bytes) -> FileType | None:
    """Identify the content from its first bytes; None for unknown or text-like content."""
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return PNG
    if head.startswith(b"\xff\xd8\xff"):
        return JPEG
    if head.startswith((b"GIF87a", b"GIF89a")):
        return GIF
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return WEBP
    if head.startswith(b"%PDF-"):
        return PDF
    if head.startswith(b"PK\x03\x04"):
        return ZIP
    if head[:4] in _PCAP_MAGICS:
        return PCAP
    return None


def looks_like_text(head: bytes) -> bool:
    """Plain text: no NUL bytes and decodable as UTF-8 (a cut multibyte tail is tolerated)."""
    checker = TextChecker()
    return checker.feed(head) and checker.finish(final=False)


class TextChecker:
    """Incremental "is this plain UTF-8 text?" check over the whole of a stream."""

    def __init__(self) -> None:
        self._decoder = codecs.getincrementaldecoder("utf-8")()

    def feed(self, chunk: bytes) -> bool:
        if b"\x00" in chunk:
            return False
        try:
            self._decoder.decode(chunk)
        except UnicodeDecodeError:
            return False
        return True

    def finish(self, *, final: bool = True) -> bool:
        """With ``final`` a dangling partial character at the end of the stream is invalid."""
        if not final:
            return True
        try:
            self._decoder.decode(b"", final=True)
        except UnicodeDecodeError:
            return False
        return True


def clean_filename(name: str | None) -> str:
    """Display-only filename: no directories, no control characters, bounded length."""
    base = (name or "").replace("\\", "/").rsplit("/", 1)[-1]
    base = unicodedata.normalize("NFC", base)
    # Control and format characters (bidi overrides such as U+202E) could disguise the extension.
    base = "".join(c for c in base if unicodedata.category(c) not in {"Cc", "Cf", "Zl", "Zp"})
    base = base.strip().strip(".")
    return (base or "file")[-MAX_FILENAME:]


@dataclass(frozen=True)
class StoredUpload:
    storage_key: str
    path: Path
    original_filename: str
    mime_type: str
    kind: EvidenceKind
    size_bytes: int
    sha256: str


def store_upload(
    source: BinaryIO, filename: str | None, directory: Path, *, max_bytes: int
) -> StoredUpload:
    """Validate and write ``source`` under ``directory`` with a random name.

    Raises ``ValidationFailedError`` (type/content problems) or ``FileTooLargeError``.
    The caller must register the returned path with ``storage.track_created``.
    """
    original = clean_filename(filename)
    expected = EXTENSIONS.get(Path(original).suffix.lower())
    if expected is None:
        raise ValidationFailedError("attachment.type_not_allowed")

    directory.mkdir(parents=True, exist_ok=True)
    key = secrets.token_hex(16)
    final = directory / key
    partial = directory / f"{key}.part"
    digest = hashlib.sha256()
    size = 0
    head = b""
    text_ok = TextChecker() if expected is TEXT else None
    text_valid = True
    try:
        with partial.open("wb") as out:
            while chunk := source.read(CHUNK):
                size += len(chunk)
                if size > max_bytes:
                    raise FileTooLargeError
                if len(head) < 4096:
                    head += chunk[: 4096 - len(head)]
                digest.update(chunk)
                if text_ok is not None and text_valid:
                    text_valid = text_ok.feed(chunk)
                out.write(chunk)
        if size == 0:
            raise ValidationFailedError("attachment.empty")
        detected = sniff(head)
        if text_ok is not None:
            content_ok = text_valid and text_ok.finish()
        else:
            content_ok = detected == expected
        if not content_ok:
            raise ValidationFailedError("attachment.content_mismatch")
        partial.replace(final)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    return StoredUpload(
        storage_key=key,
        path=final,
        original_filename=original,
        mime_type=expected.mime,
        kind=expected.kind,
        size_bytes=size,
        sha256=digest.hexdigest(),
    )


def file_type_for_mime(mime: str) -> FileType | None:
    for ft in EXTENSIONS.values():
        if ft.mime == mime:
            return ft
    return None
