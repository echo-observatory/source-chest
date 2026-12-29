"""Where a statement's excerpt is, in its document's text and in the original (README, "Locating the excerpt").

Offsets are Unicode code points, 0-based, end excluded, as in the specification (section 3.4).
"""

from __future__ import annotations

import math
import re


def _scale(offset: int, from_length: int, to_length: int) -> int:
    """An offset rescaled from one length to another, rounded half up, clamped to the target."""
    return min(to_length, max(0, math.floor(offset * to_length / from_length + 0.5)))


def _span(start: int, end: int, from_length: int, to_length: int) -> list[int]:
    a, b = _scale(start, from_length, to_length), _scale(end, from_length, to_length)
    if b <= a:  # a very short target: keep at least one character
        a, b = (min(a, to_length - 1), min(a, to_length - 1) + 1) if to_length else (0, 0)
    return [a, b]


def _trim(text: str, span: list[int]) -> list[int]:
    """A span without the white space at its edges, which a highlight would show and a quote would carry."""
    a, b = span
    while a < b and text[a].isspace():
        a += 1
    while b > a and text[b - 1].isspace():
        b -= 1
    return [a, b] if a < b else span


def locate(statement: dict, document: dict) -> dict:
    """The excerpt in the document's text, and its approximate span in the original when there is one, both
    without the white space at their edges.

    `text` is [start, end] in `document["text"]`; `text_approximate` says whether the offsets were rescaled because
    the text is no longer `source_text_length` long (specification, section 9.1). `original` is [start, end] in
    `document["original_text"]`, always approximate, or None for a document that wasn't translated.
    """
    start, end = statement["char_start"], statement["char_end"]
    length = statement["source_text_length"]
    text = document["text"] or ""
    if len(text) == length:
        located = {"text": _trim(text, [start, end]), "text_approximate": False}
    else:
        located = {"text": _trim(text, _span(start, end, length, len(text))), "text_approximate": True}
    original = document.get("original_text")
    located["original"] = (_trim(original, _span(start, end, length, len(original)))
                           if document.get("translation_status") == "translated" and original else None)
    return located


_PARAGRAPH = re.compile(r"[^\n]*\S[^\n]*")


def context(text: str, span: list[int]) -> tuple[int, str]:
    """The paragraphs a span overlaps, and one more on each side: (offset where it starts, the context)."""
    paragraphs = [(m.start(), m.end()) for m in _PARAGRAPH.finditer(text)]
    if not paragraphs:
        return 0, text
    start, end = span
    hit = [i for i, (a, b) in enumerate(paragraphs) if a < max(end, start + 1) and b > start]
    if not hit:  # the span falls between paragraphs: take the nearest one
        hit = [min(range(len(paragraphs)), key=lambda i: abs(paragraphs[i][0] - start))]
    first, last = max(0, hit[0] - 1), min(len(paragraphs) - 1, hit[-1] + 1)
    a, b = paragraphs[first][0], paragraphs[last][1]
    return a, text[a:b]
