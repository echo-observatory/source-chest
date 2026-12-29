"""Chest links and the snapshot check (README, "Links" and "Snapshot check")."""

from __future__ import annotations

import re
from urllib.parse import quote

KINDS = ("claim", "statement", "document")
_IDENTITY = re.compile(r"^(?P<base>.+_\d{8}T\d{6}Z)(?:_r(?P<revision>\d+))?$")


def encode(value: str) -> str:
    """Percent-encoded as the specification's link templates are (section 4.4): all but the unreserved characters."""
    return quote(value, safe="")


def link(chest_url: str, kind: str, item_id: str, snapshot: str | None) -> str:
    fragment = f"{kind}={encode(item_id)}"
    if snapshot:
        fragment += f"&snapshot={encode(snapshot)}"
    return f"{chest_url.split('#')[0]}#{fragment}"


def check(given: str | None, chest: str) -> str:
    """How a link's snapshot identity compares with the chest's: same, revision, other or unchecked."""
    if not given:
        return "unchecked"
    if given == chest:
        return "same"
    a, b = _IDENTITY.match(given), _IDENTITY.match(chest)
    if a and b and a["base"] == b["base"]:
        return "revision"
    return "other"


MESSAGES = {
    "revision": ("This link was made from another revision of the same snapshot. Ids name the same items across "
                 "revisions, but a corrective revision may have changed this one."),
    "other": ("This link was made from another snapshot. Ids mean nothing across snapshots: this id may name "
              "another item than the one the link meant."),
    "unchecked": "This link doesn't say which snapshot it was made from, so it couldn't be checked.",
}
