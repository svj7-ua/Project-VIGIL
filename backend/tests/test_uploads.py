from __future__ import annotations

import io
import uuid
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import storage
from app.core.errors import ValidationFailedError
from app.core.uploads import FileTooLargeError, clean_filename, store_upload
from app.shared.enums import EvidenceKind

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
MAX = 1024


def _store(tmp_path: Path, data: bytes, name: str, max_bytes: int = MAX):
    return store_upload(io.BytesIO(data), name, tmp_path / "p", max_bytes=max_bytes)


def test_valid_png_is_stored_under_a_random_name(tmp_path: Path) -> None:
    s = _store(tmp_path, PNG, "../../evil/shot.PNG")
    assert s.original_filename == "shot.PNG"
    assert s.mime_type == "image/png" and s.kind is EvidenceKind.IMAGE
    assert s.path.parent == tmp_path / "p" and s.path.read_bytes() == PNG
    assert s.storage_key.isalnum() and len(s.sha256) == 64 and s.size_bytes == len(PNG)
    assert [p.name for p in (tmp_path / "p").iterdir()] == [s.storage_key]  # no .part left


def test_text_files_need_text_content(tmp_path: Path) -> None:
    assert _store(tmp_path, "línea 1\nlínea 2".encode(), "scan.log").kind is EvidenceKind.FILE
    with pytest.raises(ValidationFailedError) as e:
        _store(tmp_path, b"\x00\x01\x02binary", "scan.log")
    assert e.value.code == "attachment.content_mismatch"


@pytest.mark.parametrize(
    "name", ["a.exe", "a.html", "a.svg", "a.js", "a.php", "a", "a.png.exe", ".png"]
)
def test_extensions_outside_the_allow_list_are_rejected(tmp_path: Path, name: str) -> None:
    with pytest.raises(ValidationFailedError) as e:
        _store(tmp_path, PNG, name)
    assert e.value.code == "attachment.type_not_allowed"


def test_content_must_match_the_extension(tmp_path: Path) -> None:
    for data, name in [
        (b"<html><script>alert(1)</script></html>", "x.png"),  # HTML renamed to png
        (PNG, "x.pdf"),
        (b"%PDF-1.7 ...", "x.png"),
    ]:
        with pytest.raises(ValidationFailedError) as e:
            _store(tmp_path, data, name)
        assert e.value.code == "attachment.content_mismatch"
    assert not any((tmp_path / "p").iterdir())  # failed uploads leave nothing behind


def test_empty_and_oversized_files(tmp_path: Path) -> None:
    with pytest.raises(ValidationFailedError) as e:
        _store(tmp_path, b"", "a.txt")
    assert e.value.code == "attachment.empty"
    with pytest.raises(FileTooLargeError):
        _store(tmp_path, PNG + b"x" * MAX, "a.png")
    assert not any((tmp_path / "p").iterdir())


def test_clean_filename() -> None:
    assert clean_filename("C:\\Users\\x\\a.png") == "a.png"
    assert clean_filename("a\x00b\n.png") == "ab.png"
    assert clean_filename(None) == "file" and clean_filename("...") == "file"
    assert len(clean_filename("x" * 1000 + ".png")) == 255


def test_file_removal_waits_for_commit_and_rollback_keeps_it(db: Session, tmp_path: Path) -> None:
    f = tmp_path / "keep.bin"
    f.write_bytes(b"1")
    storage.schedule_delete(db, f)
    db.execute(text("SELECT 1"))
    db.rollback()
    assert f.exists()  # the row still exists, so does the file

    storage.schedule_delete(db, f)
    assert f.exists()  # not yet: nothing committed
    db.commit()
    assert not f.exists()


def test_files_written_in_a_failed_transaction_are_removed(db: Session, tmp_path: Path) -> None:
    f = tmp_path / "new.bin"
    f.write_bytes(b"1")
    storage.track_created(db, f)
    db.execute(text("SELECT 1"))  # a request always has an open transaction by now
    db.rollback()
    assert not f.exists()

    g = tmp_path / "ok.bin"
    g.write_bytes(b"1")
    storage.track_created(db, g)
    db.commit()
    assert g.exists()


def test_a_whole_project_folder_can_be_scheduled(db: Session, tmp_path: Path) -> None:
    d = storage.project_dir(tmp_path, uuid.uuid4())
    d.mkdir()
    (d / "a").write_bytes(b"1")
    storage.schedule_delete(db, d)
    db.commit()
    assert not d.exists()


def test_storage_key_cannot_escape() -> None:
    with pytest.raises(ValueError):
        storage.file_path(Path("/x"), uuid.uuid4(), "../../etc/passwd")


def test_clean_filename_strips_bidi_overrides():
    from app.core.uploads import clean_filename

    assert clean_filename("factura\u202etxt.png") == "facturatxt.png"
