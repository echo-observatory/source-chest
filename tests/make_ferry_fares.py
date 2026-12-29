"""Write the test bundle tests/data/ferry-fares: an invented corpus of four short articles about island ferry fares.

Three are translated from Danish, one is in English; one of the Danish ones has no statements, so it stays out of
the chest. One statement is set aside, one is in a claim left out of the bundle, and the English text of the first
article holds a character outside the Basic Multilingual Plane (🚢) before its excerpts, which shifts JavaScript's
offsets from Python's. The schemas are those of the specification's example bundle (tests/data/swiss-dailies),
with its flex fields and its map left out. The texts, names and outlets are made up.

    uv run python tests/make_ferry_fares.py
"""

from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path

HERE = Path(__file__).parent
EXAMPLE = HERE / "data" / "swiss-dailies" / "datapackage.json"
OUT = HERE / "data" / "ferry-fares"

INFERRED_AT = "2026-12-14T09:00:00Z"
CLAIMED_AT = "2026-12-14T09:30:00Z"

DOCUMENTS = [
    {
        "id": "d-1",
        "title": "Mayor demands cheaper ferry fares",
        "original_title": "Borgmester kræver billigere færger",
        "published_at": "2026-12-03",
        "outlet": "Øposten",
        "author": "Karen Lund",
        "original_text": (
            "Ærø, 3. december. Borgmester Mette Holm kræver, at færgetaksterne sænkes fra nytår.\n\n"
            "Hun siger, at de høje priser holder pendlere væk fra øen. \"Det er dyrere at sejle til Svendborg "
            "end at flyve til København,\" siger Mette Holm.\n\n"
            "Færgeselskabet Ø-Linjen afviser kravet og peger på stigende brændstofpriser."
        ),
        "text": (
            "Ærø, 3 December. 🚢 Mayor Mette Holm demands that ferry fares be lowered from the new year.\n\n"
            "She says that the high prices keep commuters away from the island. \"It is more expensive to sail to "
            "Svendborg than to fly to Copenhagen,\" says Mette Holm.\n\n"
            "The ferry company Ø-Linjen rejects the demand and points to rising fuel prices."
        ),
    },
    {
        "id": "d-2",
        "title": "Holm repeats her demand",
        "original_title": "Holm gentager sit krav",
        "published_at": "2026-12-10",
        "outlet": "Fynske Tidende",
        "author": None,
        "original_text": (
            "Svendborg, 10. december. Mette Holm gentog torsdag sit krav om lavere færgetakster.\n\n"
            "Byrådet i Svendborg har endnu ikke taget stilling. En talsperson for Ø-Linjen ville ikke "
            "kommentere sagen."
        ),
        "text": (
            "Svendborg, 10 December. Mette Holm on Thursday repeated her demand for lower ferry fares.\n\n"
            "The city council in Svendborg has not yet taken a position. A spokesperson for Ø-Linjen would not "
            "comment on the matter."
        ),
    },
    {
        "id": "d-3",
        "title": "Ferry operators defend island fares",
        "original_title": None,
        "published_at": "2026-12-12",
        "outlet": "Nordic Shipping Review",
        "author": "J. Smith",
        "original_text": None,
        "text": (
            "Copenhagen, 12 December. The Danish Ferry Association said ticket prices on island routes reflect real "
            "operating costs.\n\n"
            "Its director, Lars Bech, told reporters that subsidies, not lower fares, are the way to help islanders."
        ),
    },
    {
        "id": "d-4",
        "title": "New timetable for the winter",
        "original_title": "Ny køreplan til vinteren",
        "published_at": "2026-12-01",
        "outlet": "Øposten",
        "author": None,
        "original_text": "Ærø, 1. december. Ø-Linjen indfører en ny køreplan fra januar.",
        "text": "Ærø, 1 December. Ø-Linjen introduces a new timetable from January.",
    },
]

ACTORS = [
    {"id": "a-1", "canonical_name": "Mette Holm", "kind": "person"},
    {"id": "a-2", "canonical_name": "Ø-Linjen", "kind": "organisation"},
    {"id": "a-3", "canonical_name": "Danish Ferry Association", "kind": "organisation"},
]

CLAIMS = [
    {"id": "c-1", "actor_id": "a-1", "text": "Ferry fares to the island should fall from the new year.",
     "text_short": "Lower ferry fares", "start_date": "2026-12-03", "end_date": "2026-12-10"},
    {"id": "c-2", "actor_id": "a-1", "text": "Expensive crossings keep commuters off the island.",
     "text_short": "Fares deter commuters", "start_date": "2026-12-03", "end_date": "2026-12-03"},
    {"id": "c-3", "actor_id": "a-2", "text": "Fuel costs stand in the way of cheaper crossings.",
     "text_short": None, "start_date": "2026-12-03", "end_date": "2026-12-03"},
    {"id": "c-4", "actor_id": "a-3", "text": "Island ticket prices match what the routes cost to run.",
     "text_short": "Prices match costs", "start_date": "2026-12-12", "end_date": "2026-12-12"},
]

# (id, document, claim, status, statement, excerpt as it is in the document's text, raw aliases)
STATEMENTS = [
    ("d-1-s1", "d-1", "c-1", "claimed", "Ferry fares must be lowered from the new year.",
     "Mayor Mette Holm demands that ferry fares be lowered from the new year.", ["Mette Holm"]),
    ("d-1-s2", "d-1", "c-2", "claimed", "The high prices keep commuters away from the island.",
     "She says that the high prices keep commuters away from the island. \"It is more expensive to sail to "
     "Svendborg than to fly to Copenhagen,\" says Mette Holm.", ["She", "Mette Holm"]),
    ("d-1-s3", "d-1", "c-3", "claimed", "Rising fuel prices stand against the demand for lower fares.",
     "The ferry company Ø-Linjen rejects the demand and points to rising fuel prices.", ["Ø-Linjen"]),
    ("d-2-s1", "d-2", "c-1", "claimed", "Ferry fares must be lower.",
     "Mette Holm on Thursday repeated her demand for lower ferry fares.", ["Mette Holm"]),
    ("d-2-s2", "d-2", None, "set-aside", "The city council in Svendborg has not yet taken a position.",
     "The city council in Svendborg has not yet taken a position.", ["base_author"]),
    ("d-3-s1", "d-3", "c-4", "claimed", "Ticket prices on island routes reflect real operating costs.",
     "The Danish Ferry Association said ticket prices on island routes reflect real operating costs.",
     ["The Danish Ferry Association"]),
    ("d-3-s2", "d-3", None, "claim-rejected", "Subsidies, not lower fares, are the way to help islanders.",
     "Its director, Lars Bech, told reporters that subsidies, not lower fares, are the way to help islanders.",
     ["Lars Bech"]),
]

FIELDS = {
    "source_documents": ["id", "text", "origin_system", "origin_id", "type", "updated_at", "published_at", "title",
                         "url", "outlet", "author", "author_source", "license", "language", "main_point",
                         "translation_status", "original_text", "original_title", "original_language",
                         "inference_status"],
    "inferred_actors": ["id", "canonical_name", "kind"],
    "inferred_statements": ["id", "source_document_id", "claim_id", "claim_status", "text", "inferred_at",
                            "inference_tool", "inference_version", "source_text_length", "char_start", "char_end",
                            "raw_actor_aliases"],
    "inferred_claims": ["id", "actor_id", "text", "text_short", "inferred_at", "inference_tool", "inference_version",
                        "start_date", "end_date"],
}


def rows():
    docs = []
    for i, d in enumerate(DOCUMENTS, 1):
        translated = d["original_text"] is not None
        docs.append({
            "id": d["id"], "text": d["text"], "origin_system": "example-archive", "origin_id": f"x-{i:03}",
            "type": "article", "updated_at": "2026-12-13T06:00:00Z", "published_at": d["published_at"],
            "title": d["title"], "url": f"https://example.org/articles/{d['id']}", "outlet": d["outlet"],
            "author": d["author"], "author_source": "metadata" if d["author"] else None, "license": None,
            "language": "en", "main_point": None,
            "translation_status": "translated" if translated else None,
            "original_text": d["original_text"], "original_title": d["original_title"],
            "original_language": "da" if translated else None, "inference_status": "ok",
        })
    texts = {d["id"]: d["text"] for d in DOCUMENTS}
    statements = []
    for sid, doc, claim, status, text, excerpt, aliases in STATEMENTS:
        start = texts[doc].index(excerpt)
        statements.append({
            "id": sid, "source_document_id": doc, "claim_id": claim, "claim_status": status, "text": text,
            "inferred_at": INFERRED_AT, "inference_tool": "karaage", "inference_version": "3.1.0",
            "source_text_length": len(texts[doc]), "char_start": start, "char_end": start + len(excerpt),
            "raw_actor_aliases": json.dumps(aliases, ensure_ascii=False),
        })
    claims = [{**c, "inferred_at": CLAIMED_AT, "inference_tool": "obs-claim-builder", "inference_version": "0.2.0"}
              for c in CLAIMS]
    return {"source_documents": docs, "inferred_actors": ACTORS, "inferred_statements": statements,
            "inferred_claims": claims}


def descriptor() -> dict:
    example = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    resources = []
    for r in example["resources"]:
        if r["name"] not in FIELDS:
            continue
        fields = {f["name"]: f for f in r["schema"]["fields"]}
        resources.append({**r, "schema": {**r["schema"], "fields": [fields[n] for n in FIELDS[r["name"]]]}})
    return {
        "$schema": example["$schema"],
        "name": "ferry-fares",
        "title": "Island ferry fares (invented)",
        "description": "An invented test corpus: four short articles about the fares of island ferries, three of them "
                       "translated from Danish.",
        "created": "2026-12-14T10:00:00Z",
        "snapshot": {
            "spec_version": "2.1.0",
            "producer": {"name": "make_ferry_fares", "version": "1"},
            "statement_inference": {"description": "Invented statements, written by hand for the tests."},
            "claim_inference": {"description": "Invented claims, one actor each, written by hand for the tests."},
            "revisions": [
                {"revision": 1, "at": "2026-12-15T08:00:00Z", "tool": {"name": "manual"},
                 "description": "Renamed actor a-3 to its English name.",
                 "reads": [], "writes": ["inferred_actors.canonical_name"]},
            ],
        },
        "resources": resources,
    }


def write():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "data").mkdir(parents=True)
    (OUT / "datapackage.json").write_text(json.dumps(descriptor(), ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    for name, table in rows().items():
        with open(OUT / "data" / f"{name}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(FIELDS[name])
            for row in table:
                w.writerow(["" if row.get(n) is None else row[n] for n in FIELDS[name]])


if __name__ == "__main__":
    write()
