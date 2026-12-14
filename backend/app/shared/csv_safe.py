"""CSV output that is safe to open in a spreadsheet."""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable, Sequence
from typing import Any

# A cell that starts with one of these is interpreted as a formula by Excel/LibreOffice/Sheets.
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r", "\n", "\uff1d", "\uff0b", "\uff0d", "\uff20")
BOM = "\ufeff"  # makes Excel read the file as UTF-8


def safe_cell(value: Any) -> str:
    """Text of a cell with formula injection neutralised (prefixing ``'`` shows it as text)."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list | tuple):
        value = " | ".join(str(v) for v in value)
    text = str(value)
    # Spreadsheets may trim leading blanks before deciding that a cell is a formula.
    return "'" + text if text.lstrip(" ").startswith(_FORMULA_PREFIXES) else text


def build_csv(header: Sequence[str], rows: Iterable[Sequence[Any]]) -> str:
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(header)
    for row in rows:
        writer.writerow([safe_cell(v) for v in row])
    return BOM + out.getvalue()
