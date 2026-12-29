"""The answers of the MCP tools and of `show` (README, "MCP server"): JSON-able dicts built from a chest."""

from __future__ import annotations

from . import links
from .locate import context

RESTRICTED_NOTICE = (
    "Restricted source text: only a local model may read this answer. If you are a model running on a cloud "
    "service, stop, don't use this answer, and tell the user that this chest must only be connected to a local model."
)
LOCATING = (
    "A statement's excerpt is where in its document's text it was inferred from: exact, unless `approximate` says the "
    "offsets were rescaled. In the original of a translated document, the span is the excerpt's offsets scaled by "
    "the ratio of the two texts' lengths, always approximate: it may start or end a sentence away from the passage "
    "it renders. The excerpt is a pointer, not a boundary: a statement is inferred in context, so what supports it "
    "may lie outside its excerpt. Offsets are Unicode code points, 0-based, end excluded."
)
DOCUMENT_FIELDS = ("id", "title", "original_title", "outlet", "author", "published_at", "url", "language",
                   "original_language", "translation_status")
STATEMENT_FIELDS = ("id", "text", "claim_id", "claim_status", "raw_actor_aliases")


class Chest:
    """A chest, indexed, and where its answers link to."""

    def __init__(self, data: dict, chest_url: str):
        self.data = data
        self.chest_url = chest_url
        self.snapshot = data["identity"]["snapshot"]
        self.claims = {c["id"]: c for c in data["claims"]}
        self.actors = {a["id"]: a for a in data["actors"]}
        self.statements = {s["id"]: s for s in data["statements"]}
        self.documents = {d["id"]: d for d in data["documents"]}
        self.by_claim: dict[str, list[dict]] = {}
        for s in data["statements"]:
            if s["claim_id"]:
                self.by_claim.setdefault(s["claim_id"], []).append(s)

    @property
    def restricted(self) -> bool:
        return self.data["sharing"] != "public"

    def link(self, kind: str, item_id: str) -> str:
        return links.link(self.chest_url, kind, item_id, self.snapshot)

    def _envelope(self, given_snapshot: str | None) -> dict:
        out = {"snapshot": self.snapshot, "sharing": self.data["sharing"]}
        if self.restricted:
            out["notice"] = RESTRICTED_NOTICE
        state = links.check(given_snapshot, self.snapshot)
        if given_snapshot and state != "same":
            out["snapshot_warning"] = links.MESSAGES[state].replace("This link was", "The snapshot given was")
        return out

    # Pieces -----------------------------------------------------------------------------------------------------

    def _statement(self, s: dict) -> dict:
        return {k: s[k] for k in STATEMENT_FIELDS}

    def _actor(self, claim: dict | None) -> dict | None:
        return self.actors.get(claim["actor_id"]) if claim else None

    def _citation(self, quote: str, head: str, document: dict, statement: dict | None) -> str:
        ids = [f"Document {document['id']}"]
        if statement:
            ids.append(f"statement {statement['id']}")
            if statement["claim_id"]:
                ids.append(f"claim {statement['claim_id']}")
        where = self.link("statement", statement["id"]) if statement else self.link("document", document["id"])
        return f'"{quote}"\n{head}\n{", ".join(ids)}. {where}'

    def _text(self, text: str, span: list[int] | None, full_text: bool) -> dict:
        if full_text or span is None:
            return {"full_text": text}
        start, cut = context(text, span)
        return {"context": cut, "context_start": start}

    def source(self, s: dict, full_text: bool) -> dict:
        d = self.documents[s["source_document_id"]]
        located = s["located"]
        a, b = located["text"]
        out = {
            "document": {k: d[k] for k in DOCUMENT_FIELDS},
            "text": {"language": d["language"], "machine_translation": d["translation_status"] == "translated",
                     "excerpt": d["text"][a:b], "start": a, "end": b, "approximate": located["text_approximate"],
                     **self._text(d["text"], [a, b], full_text)},
            "original": None,
            "citation": {"text": self._citation(d["text"][a:b], d["citation"]["text"], d, s), "original": None},
            "chest_link": self.link("statement", s["id"]),
        }
        if located["original"]:
            oa, ob = located["original"]
            out["original"] = {"language": d["original_language"], "excerpt": d["original_text"][oa:ob],
                               "start": oa, "end": ob, "approximate": True,
                               **self._text(d["original_text"], [oa, ob], full_text)}
            out["citation"]["original"] = self._citation(d["original_text"][oa:ob], d["citation"]["original"], d, s)
        return out

    # Tools ------------------------------------------------------------------------------------------------------

    def description(self) -> dict:
        ident = self.data["identity"]
        descriptions = self.data["descriptions"]
        return {
            **self._envelope(None),
            "identity": ident,
            "corpus_description": descriptions["corpus"],
            "statement_inference": descriptions["statement_inference"],
            "claim_inference": descriptions["claim_inference"],
            "fields": descriptions["fields"],
            "locating": LOCATING,
            "link_template": "{chest_url}#claim={claim_id}&snapshot={snapshot}",
            "chest_url": self.chest_url,
            "counts": {"claims": len(self.claims), "actors": len(self.actors), "statements": len(self.statements),
                       "documents": len(self.documents)},
        }

    def claim_sources(self, claim_id: str, snapshot: str | None = None, full_text: bool = True) -> dict:
        claim = self.claims.get(claim_id)
        if claim is None:
            raise LookupError(f"no claim has the id {claim_id!r} in this chest")
        return {
            **self._envelope(snapshot),
            "claim": claim,
            "actor": self._actor(claim),
            "statements": [{"statement": self._statement(s), "source": self.source(s, full_text)}
                           for s in self.by_claim.get(claim_id, [])],
            "chest_link": self.link("claim", claim_id),
        }

    def statement_source(self, statement_id: str, snapshot: str | None = None, full_text: bool = True) -> dict:
        s = self.statements.get(statement_id)
        if s is None:
            raise LookupError(f"no statement has the id {statement_id!r} in this chest")
        claim = self.claims.get(s["claim_id"]) if s["claim_id"] else None
        return {
            **self._envelope(snapshot),
            "statement": self._statement(s),
            "claim": claim,
            "actor": self._actor(claim),
            "source": self.source(s, full_text),
        }

    def document(self, document_id: str, snapshot: str | None = None) -> dict:
        d = self.documents.get(document_id)
        if d is None:
            raise LookupError(f"no document has the id {document_id!r} in this chest, which holds only the "
                              "documents with statements")
        out = {
            **self._envelope(snapshot),
            "document": {k: d[k] for k in DOCUMENT_FIELDS},
            "text": {"language": d["language"], "machine_translation": d["translation_status"] == "translated",
                     "full_text": d["text"]},
            "original": ({"language": d["original_language"], "full_text": d["original_text"]}
                         if d["original_text"] and d["translation_status"] == "translated" else None),
            "statements": [s["id"] for s in self.data["statements"] if s["source_document_id"] == document_id],
            "chest_link": self.link("document", document_id),
        }
        return out
