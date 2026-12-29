"""The chest's page: its template, its own stylesheet and its script, with obs-report-style's inlined."""

from __future__ import annotations

import html
import re
from importlib import resources

import obs_report_style as style

_FILES = resources.files(__name__)
_PLACEHOLDER = re.compile(r"__([A-Z_]+)__")


def render(meta_json: str, data_b64: str, meta: dict) -> str:
    """The page, with the chest's blocks in it. Placeholders are filled in one pass, so nothing inserted is read
    as a placeholder."""
    identity = meta["identity"]
    values = {
        "TITLE": html.escape(f"{identity.get('title') or identity.get('slug')} · source chest"),
        "STYLE": style.stylesheet(),
        "CHEST_CSS": (_FILES / "chest.css").read_text(encoding="utf-8"),
        "STYLE_JS": style.script(),
        "CHEST_JS": (_FILES / "chest.js").read_text(encoding="utf-8"),
        "META": meta_json,
        "DATA": data_b64,
    }
    template = (_FILES / "chest.html").read_text(encoding="utf-8")
    return _PLACEHOLDER.sub(lambda m: values[m.group(1)], template)
