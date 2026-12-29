"""Build a chest from a bundle: the fixed list of what goes in (README, "The chest").

A chest is a JSON-able dict. Beyond the bundle's fields, it carries what the page and the server would otherwise
both compute: where each statement's excerpt is (locate.py), the language names, and the head of each citation.
"""

from __future__ import annotations

import json
from importlib.metadata import PackageNotFoundError, version

from obs_corpus_snapshot import sharing as sharing_labels

from .bundle import Bundle
from .locate import locate

FORMAT = "source-chest"
FORMAT_VERSION = 1
RECOMMENDED_MAX_DOCUMENTS = 10_000

# The fields a chest keeps, per resource, in this order (README, "The chest"). A conventional field the bundle
# doesn't declare is null.
FIELDS = {
    "inferred_claims": ["id", "actor_id", "text", "text_short", "start_date", "end_date"],
    "inferred_actors": ["id", "canonical_name", "kind"],
    "inferred_statements": ["id", "source_document_id", "claim_id", "claim_status", "text", "char_start", "char_end",
                            "source_text_length", "raw_actor_aliases"],
    "source_documents": ["id", "title", "original_title", "outlet", "author", "published_at", "url", "language",
                         "original_language", "translation_status", "text", "original_text"],
}
INTEGERS = {"char_start", "char_end", "source_text_length"}
ARRAYS = {"raw_actor_aliases"}

LANGUAGES = {
    "da": "Danish", "de": "German", "en": "English", "es": "Spanish", "fi": "Finnish", "fr": "French",
    "is": "Icelandic", "it": "Italian", "nb": "Norwegian", "nl": "Dutch", "nn": "Norwegian", "no": "Norwegian",
    "pl": "Polish", "pt": "Portuguese", "sv": "Swedish",
}


def language_name(tag: str | None) -> str | None:
    """A BCP 47 tag's language in English, by its primary subtag; the tag itself when unknown."""
    if not tag:
        return None
    return LANGUAGES.get(tag.split("-")[0].lower(), tag)


def tool_version() -> str:
    try:
        return version("source-chest")
    except PackageNotFoundError:
        return "unknown"


def _value(name: str, raw: str | None):
    if raw is None:
        return None
    if name in INTEGERS:
        return int(raw)
    if name in ARRAYS:
        return json.loads(raw)
    return raw


def _rows(bundle: Bundle, resource: str) -> list[dict]:
    names = FIELDS[resource]
    return [{n: _value(n, row.get(n)) for n in names} for row in bundle.table(resource)]


def _citation_head(document: dict, *, original: bool) -> str:
    """The citation's lines between the quote and the chest's ids (README, "Copy with citation")."""
    title = document["original_title"] if original and document["original_title"] else document["title"]
    source = ", ".join(x for x in (document["outlet"], f'"{title}"' if title else None, document["published_at"]) if x)
    if document["url"]:
        source = f"{source}. {document['url']}" if source else document["url"]
    if original:
        language = document["original_language_name"]
    elif document["translation_status"] == "translated":
        language = f"{document['language_name'] or 'English'}; machine translation of the {document['original_language_name'] or 'source'} original"
        if document["original_title"]:
            language += f', "{document["original_title"]}"'
    else:
        language = document["language_name"]
    return "\n".join(x for x in (source, language) if x)


def build(bundle: Bundle) -> tuple[dict, list[str]]:
    """The chest, and the warnings of the build."""
    warnings: list[str] = []
    labels = sharing_labels(bundle.descriptor)["fields"]

    statements = _rows(bundle, "inferred_statements")
    cited = {s["source_document_id"] for s in statements}
    documents = [d for d in _rows(bundle, "source_documents") if d["id"] in cited]
    for d in documents:
        d["language_name"] = language_name(d["language"])
        d["original_language_name"] = language_name(d["original_language"])
        d["citation"] = {"text": _citation_head(d, original=False),
                         "original": _citation_head(d, original=True) if d["original_text"] else None}
    by_id = {d["id"]: d for d in documents}
    for s in statements:
        s["located"] = locate(s, by_id[s["source_document_id"]])

    fields = {}
    restricted = []
    for resource, names in FIELDS.items():
        for name in names:
            declared = bundle.field(resource, name)
            if declared is None:
                continue
            label = labels.get(f"{resource}.{name}", "restricted")
            fields[f"{resource}.{name}"] = {"description": declared.get("description"), "sharing": label}
            if label != "public":
                restricted.append(f"{resource}.{name}")

    if len(documents) > RECOMMENDED_MAX_DOCUMENTS:
        warnings.append(f"the chest holds {len(documents):,} documents, more than the recommended maximum of "
                        f"{RECOMMENDED_MAX_DOCUMENTS:,}: the page may be slow to open and to unlock")

    snap = bundle.snapshot
    chest = {
        "format": FORMAT,
        "format_version": FORMAT_VERSION,
        "tool": {"name": "source-chest", "version": tool_version()},
        "identity": {
            "slug": bundle.descriptor.get("name"),
            "title": bundle.descriptor.get("title"),
            "created": bundle.descriptor.get("created"),
            "revision": bundle.revision,
            "spec_version": snap.get("spec_version"),
            "snapshot": bundle.identity,
        },
        "sharing": "restricted" if restricted else "public",
        "restricted_fields": restricted,
        "descriptions": {
            "corpus": bundle.descriptor.get("description"),
            "statement_inference": (snap.get("statement_inference") or {}).get("description"),
            "claim_inference": (snap.get("claim_inference") or {}).get("description"),
            "fields": fields,
        },
        "claims": _rows(bundle, "inferred_claims"),
        "actors": _rows(bundle, "inferred_actors"),
        "statements": statements,
        "documents": documents,
    }
    return chest, warnings
