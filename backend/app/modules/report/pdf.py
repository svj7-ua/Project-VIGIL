"""A small, dependency-free PDF writer: A4 pages, wrapped text, headings and tables.

Only what the project report needs. Text uses the standard Helvetica/Courier fonts with
WinAnsi encoding (Spanish and English accents work; characters outside it become "?"), so no
font is embedded. Widths are Helvetica's, so wrapping is accurate to within a few percent.
"""

from __future__ import annotations

import re
import unicodedata
import zlib
from collections.abc import Sequence
from datetime import UTC, datetime

Color = tuple[float, float, float]
Cell = str | tuple[str, Color]

PAGE_W, PAGE_H = 595.28, 841.89
MARGIN = 50.0
TOP = 56.0
BOTTOM = 52.0
CONTENT_W = PAGE_W - 2 * MARGIN
BLACK: Color = (0.1, 0.12, 0.14)
MUTED: Color = (0.4, 0.45, 0.5)
ACCENT: Color = (0.04, 0.45, 0.36)

_LOWER = dict(
    zip(
        "abcdefghijklmnopqrstuvwxyz",
        (556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333)
        + (500, 278, 556, 500, 722, 500, 500, 500),
        strict=True,
    )
)
_UPPER = dict(
    zip(
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        (667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778, 667, 778, 722)
        + (667, 611, 722, 667, 944, 667, 667, 611),
        strict=True,
    )
)
_PUNCT = {
    " ": 278, ".": 278, ",": 278, ":": 278, ";": 278, "-": 333, "(": 333, ")": 333, "/": 278,
    "|": 260, "!": 278, "'": 191, "[": 278, "]": 278, "%": 889, "&": 667, "@": 1015, "*": 389,
    '"': 355, "+": 584, "=": 584, "<": 584, ">": 584, "~": 584, "{": 334, "}": 334, "\\": 278,
    "`": 333, "^": 469,
}  # fmt: skip
_REPLACEMENTS = {
    "\u201c": '"', "\u201d": '"', "\u2018": "'", "\u2019": "'", "\u2013": "-", "\u2014": "-",
    "\u2026": "...", "\u2022": "-", "\u2192": "->", "\u00a0": " ", "\t": "    ",
}  # fmt: skip
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")


def clean(text: str) -> str:
    """Text the standard fonts can show: no control characters, typographic marks simplified."""
    for old, new in _REPLACEMENTS.items():
        text = text.replace(old, new)
    text = _CONTROL.sub("", text.replace("\r\n", "\n").replace("\r", "\n"))
    return text.encode("cp1252", "replace").decode("cp1252")


_GLYPH_CACHE: dict[str, float] = {}


def _glyph(ch: str) -> float:
    cached = _GLYPH_CACHE.get(ch)
    if cached is None:
        cached = _GLYPH_CACHE[ch] = _glyph_width(ch)
    return cached


def _glyph_width(ch: str) -> float:
    if ch in _LOWER:
        return _LOWER[ch]
    if ch in _UPPER:
        return _UPPER[ch]
    if ch in _PUNCT:
        return _PUNCT[ch]
    base = unicodedata.normalize("NFD", ch)[0]
    return _LOWER.get(base) or _UPPER.get(base) or 556


def text_width(text: str, size: float, font: str = "F1") -> float:
    if font == "F3":
        return len(text) * 0.6 * size
    factor = 1.1 if font == "F2" else 1.03  # bold is wider; keep a small safety margin
    return sum(_glyph(c) for c in text) * size * factor / 1000


def wrap(text: str, width: float, size: float, font: str = "F1") -> list[str]:
    """Greedy word wrap; words longer than a line are broken."""
    lines: list[str] = []
    for paragraph in clean(text).split("\n"):
        current = ""
        for word in paragraph.split(" "):
            candidate = f"{current} {word}" if current else word
            if text_width(candidate, size, font) <= width:
                current = candidate
                continue
            if current:
                lines.append(current)
            current = ""
            used = 0.0
            for ch in word:  # a word longer than a line is broken, in one linear pass
                w = text_width(ch, size, font)
                if used + w > width and current:
                    lines.append(current)
                    current, used = "", 0.0
                current += ch
                used += w
        lines.append(current)
    return lines


def _literal(text: str) -> bytes:
    data = text.encode("cp1252", "replace")
    out = bytearray(b"(")
    for byte in data:
        if byte in b"()\\":
            out += b"\\" + bytes([byte])
        elif byte < 32 or byte > 126:
            out += b"\\%03o" % byte
        else:
            out.append(byte)
    out += b")"
    return bytes(out)


def _rgb(color: Color) -> bytes:
    return b"%.3f %.3f %.3f" % color


class PdfDocument:
    def __init__(self, title: str, footer: str, page_label: str) -> None:
        """``page_label`` is a format string with ``{n}`` and ``{total}``."""
        self.title = clean(title)
        self.footer = clean(footer)
        self.page_label = page_label
        self._pages: list[list[bytes]] = []
        self.y = TOP
        self.new_page()

    # -- pages and primitives ---------------------------------------------------------------
    def new_page(self) -> None:
        self._pages.append([])
        self.y = TOP

    def _ensure(self, height: float) -> None:
        if self.y + height > PAGE_H - BOTTOM:
            self.new_page()

    def _op(self, data: bytes) -> None:
        self._pages[-1].append(data)

    def _text(
        self, text: str, x: float, y_top: float, size: float, font: str, color: Color
    ) -> None:
        y = PAGE_H - y_top - size
        self._op(
            b"BT /%b %.2f Tf %b rg %.2f %.2f Td %b Tj ET"
            % (font.encode(), size, _rgb(color), x, y, _literal(clean(text)))
        )

    def _rect(self, x: float, y_top: float, w: float, h: float, color: Color) -> None:
        self._op(b"%b rg %.2f %.2f %.2f %.2f re f" % (_rgb(color), x, PAGE_H - y_top - h, w, h))

    def _line(self, x1: float, x2: float, y_top: float, color: Color, width: float = 0.5) -> None:
        y = PAGE_H - y_top
        self._op(b"%b RG %.2f w %.2f %.2f m %.2f %.2f l S" % (_rgb(color), width, x1, y, x2, y))

    # -- flow elements ----------------------------------------------------------------------
    def spacer(self, height: float) -> None:
        self.y += height

    def rule(self) -> None:
        self._ensure(8)
        self._line(MARGIN, PAGE_W - MARGIN, self.y + 3, (0.8, 0.84, 0.87))
        self.y += 8

    def paragraph(
        self,
        text: str,
        *,
        size: float = 10,
        font: str = "F1",
        color: Color = BLACK,
        indent: float = 0,
        gap: float = 5,
    ) -> None:
        leading = size * 1.35
        for line in wrap(text[:60_000], CONTENT_W - indent, size, font):
            self._ensure(leading)
            if line:
                self._text(line, MARGIN + indent, self.y, size, font, color)
            self.y += leading
        self.y += gap

    def heading(self, text: str, level: int = 1) -> None:
        size = {1: 17, 2: 13, 3: 11}[level]
        lines = wrap(text[:2000], CONTENT_W, size, "F2")
        self._ensure(size * 2.2 + size * 1.3 * min(len(lines), 2))  # keep it with what follows
        self.y += size * (0.6 if level > 1 else 0.9)
        for line in lines:
            self._ensure(size * 1.3)
            self._text(line, MARGIN, self.y, size, "F2", ACCENT if level == 1 else BLACK)
            self.y += size * 1.3
        if level == 1:
            self._line(MARGIN, PAGE_W - MARGIN, self.y, ACCENT, 0.8)
        self.y += 5

    def labelled(self, label: str, value: str) -> None:
        """A bold label followed by wrapped text, for report fields."""
        if not value.strip():
            return
        self._ensure(24)
        self._text(label, MARGIN, self.y, 9, "F2", MUTED)
        self.y += 12
        self.paragraph(value, size=9.5, indent=8, gap=4)

    def key_values(self, pairs: Sequence[tuple[str, str]], key_width: float = 120) -> None:
        for key, value in pairs:
            lines = wrap(value or "-", CONTENT_W - key_width, 10)
            self._ensure(14 * len(lines))
            self._text(key, MARGIN, self.y, 10, "F2", MUTED)
            for line in lines:
                self._text(line, MARGIN + key_width, self.y, 10, "F1", BLACK)
                self.y += 14

    def table(
        self,
        headers: Sequence[str],
        rows: Sequence[Sequence[Cell]],
        widths: Sequence[float],
        *,
        size: float = 8.5,
        max_lines: int = 10,
    ) -> None:
        """``widths`` are relative; cells are clipped to ``max_lines`` lines."""
        total = sum(widths)
        cols = [CONTENT_W * w / total for w in widths]
        leading = size * 1.3
        pad = 3.0

        def draw_header() -> None:
            self._ensure(leading + 2 * pad + 20)
            self._rect(MARGIN, self.y, CONTENT_W, leading + 2 * pad, (0.9, 0.94, 0.95))
            x = MARGIN
            for head, width in zip(headers, cols, strict=True):
                self._text(head, x + pad, self.y + pad, size, "F2", BLACK)
                x += width
            self.y += leading + 2 * pad

        draw_header()
        for row in rows:
            wrapped: list[tuple[list[str], Color]] = []
            for cell, width in zip(row, cols, strict=True):
                text, color = (cell, BLACK) if isinstance(cell, str) else cell
                # Never lay out more than can be shown (also bounds the work on huge cells).
                text = text[: max_lines * 400]
                lines = wrap(text, width - 2 * pad, size)
                if len(lines) > max_lines:
                    lines = [*lines[: max_lines - 1], lines[max_lines - 1].rstrip() + " ..."]
                wrapped.append((lines, color))
            height = max(len(lines) for lines, _ in wrapped) * leading + 2 * pad
            if self.y + height > PAGE_H - BOTTOM:
                self.new_page()
                draw_header()
            x = MARGIN
            for (lines, color), width in zip(wrapped, cols, strict=True):
                for i, line in enumerate(lines):
                    if line:
                        self._text(line, x + pad, self.y + pad + i * leading, size, "F1", color)
                x += width
            self.y += height
            self._line(MARGIN, PAGE_W - MARGIN, self.y, (0.85, 0.88, 0.9), 0.4)
        self.y += 8

    # -- output -----------------------------------------------------------------------------
    def finish(self) -> bytes:
        total = len(self._pages)
        for number, page in enumerate(self._pages, start=1):
            y = PAGE_H - 30
            page.append(
                b"BT /F1 8 Tf %b rg %.2f %.2f Td %b Tj ET"
                % (_rgb(MUTED), MARGIN, y, _literal(self.footer))
            )
            label = clean(self.page_label.format(n=number, total=total))
            x = PAGE_W - MARGIN - text_width(label, 8)
            page.append(
                b"BT /F1 8 Tf %b rg %.2f %.2f Td %b Tj ET" % (_rgb(MUTED), x, y, _literal(label))
            )

        objects: list[bytes] = []

        def add(body: bytes) -> int:
            objects.append(body)
            return len(objects)

        add(b"<< /Type /Catalog /Pages 2 0 R >>")  # 1
        add(b"")  # 2: Pages, filled below
        for font in ("Helvetica", "Helvetica-Bold", "Courier"):  # 3, 4, 5
            add(
                b"<< /Type /Font /Subtype /Type1 /BaseFont /%b /Encoding /WinAnsiEncoding >>"
                % font.encode()
            )
        title = b"<FEFF" + self.title.encode("utf-16-be").hex().upper().encode() + b">"
        stamp = datetime.now(UTC).strftime("D:%Y%m%d%H%M%SZ").encode()
        add(  # 6
            b"<< /Title %b /Producer (VIGIL) /Creator (VIGIL) /CreationDate (%b) >>"
            % (title, stamp)
        )
        kids: list[int] = []
        for page in self._pages:
            stream = zlib.compress(b"\n".join(page))
            content = add(
                b"<< /Length %d /Filter /FlateDecode >>\nstream\n%b\nendstream"
                % (len(stream), stream)
            )
            kids.append(
                add(
                    b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.2f %.2f] "
                    b"/Resources << /Font << /F1 3 0 R /F2 4 0 R /F3 5 0 R >> >> "
                    b"/Contents %d 0 R >>" % (PAGE_W, PAGE_H, content)
                )
            )
        objects[1] = b"<< /Type /Pages /Kids [%b] /Count %d >>" % (
            b" ".join(b"%d 0 R" % k for k in kids),
            len(kids),
        )

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets: list[int] = []
        for number, body in enumerate(objects, start=1):
            offsets.append(len(out))
            out += b"%d 0 obj\n%b\nendobj\n" % (number, body)
        xref = len(out)
        out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
        for offset in offsets:
            out += b"%010d 00000 n \n" % offset
        out += b"trailer\n<< /Size %d /Root 1 0 R /Info 6 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
            len(objects) + 1,
            xref,
        )
        return bytes(out)
