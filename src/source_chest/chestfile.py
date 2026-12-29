"""The chest file: one HTML page that carries the chest (README, "Outputs").

The page holds two blocks: `chest-meta`, in clear, with what the locked page may show (the identity, the sharing,
the lock's parameters), and `chest-data`, the chest as gzip-compressed JSON in base64, encrypted when locked. The
server reads the same file back.
"""

from __future__ import annotations

import base64
import gzip
import json
import re
from pathlib import Path

from . import crypto
from .page import render

_BLOCK = re.compile(r'<script type="(?:application/json|text/plain)" id="(chest-meta|chest-data)">(.*?)</script>', re.S)


class ChestFileError(Exception):
    """The file is not a chest this version can read."""


def _script_json(value: dict) -> str:
    """JSON that can't close its <script> element."""
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def write(chest: dict, path: Path, password: str | None) -> None:
    data = gzip.compress(json.dumps(chest, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), mtime=0)
    meta = {"format": chest["format"], "format_version": chest["format_version"], "tool": chest["tool"],
            "identity": chest["identity"], "sharing": chest["sharing"], "lock": None}
    if password is not None:
        meta["lock"], data = crypto.encrypt(data, password)
    html = render(_script_json(meta), base64.b64encode(data).decode("ascii"), meta)
    path.write_text(html, encoding="utf-8")


def read_meta(path: Path) -> tuple[dict, str]:
    try:
        html = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise ChestFileError(f"can't read {path.name}: {e}") from None
    blocks = dict(_BLOCK.findall(html))
    if "chest-meta" not in blocks or "chest-data" not in blocks:
        raise ChestFileError(f"{path.name} is not a chest")
    meta = json.loads(blocks["chest-meta"])
    if meta.get("format") != "source-chest" or meta.get("format_version") != 1:
        raise ChestFileError(f"{path.name} is a chest of a format this version doesn't read")
    return meta, blocks["chest-data"]


def read(path: Path, password: str | None) -> dict:
    """The chest a file holds. A locked one needs its password (crypto.WrongPassword when it doesn't open)."""
    meta, data = read_meta(path)
    raw = base64.b64decode(data)
    if meta.get("lock"):
        if password is None:
            raise ChestFileError(f"{path.name} is locked: give its password with --password-file or "
                                 "SOURCE_CHEST_PASSWORD")
        raw = crypto.decrypt(meta["lock"], raw, password)
    return json.loads(gzip.decompress(raw))
