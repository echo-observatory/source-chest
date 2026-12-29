"""The answers of the MCP tools and of `show` (README, "MCP server")."""

from __future__ import annotations

import pytest

from conftest import all_public, copy_bundle
from source_chest.answers import RESTRICTED_NOTICE, Chest
from source_chest.bundle import open_bundle
from source_chest.chest import build

OWN = "ferry-fares_20261214T100000Z_r1"
URL = "https://chests.example.org/ferry.chest.html"


def test_description(chest):
    answer = chest.description()
    assert answer["snapshot"] == OWN and answer["sharing"] == "restricted" and answer["notice"] == RESTRICTED_NOTICE
    assert answer["counts"] == {"claims": 4, "actors": 3, "statements": 7, "documents": 3}
    assert answer["link_template"] == "{chest_url}#claim={claim_id}&snapshot={snapshot}"
    assert answer["chest_url"] == URL
    assert answer["fields"]["source_documents.text"]["sharing"] == "restricted"


def test_claim_sources(chest):
    answer = chest.claim_sources("c-1")
    assert answer["claim"]["text"] == "Ferry fares to the island should fall from the new year."
    assert answer["actor"]["canonical_name"] == "Mette Holm"
    assert [s["statement"]["id"] for s in answer["statements"]] == ["d-1-s1", "d-2-s1"]
    assert answer["chest_link"] == f"{URL}#claim=c-1&snapshot={OWN}"
    source = answer["statements"][1]["source"]
    assert source["text"]["excerpt"] == "Mette Holm on Thursday repeated her demand for lower ferry fares."
    assert source["text"]["machine_translation"] is True and source["text"]["approximate"] is False
    assert source["text"]["full_text"].startswith("Svendborg, 10 December.")
    assert source["original"]["approximate"] is True and source["original"]["language"] == "da"
    assert "gentog torsdag sit krav" in source["original"]["excerpt"]
    assert source["chest_link"] == f"{URL}#statement=d-2-s1&snapshot={OWN}"


def test_citations(chest):
    source = chest.statement_source("d-1-s1")["source"]
    assert source["citation"]["text"] == (
        '"Mayor Mette Holm demands that ferry fares be lowered from the new year."\n'
        'Øposten, "Mayor demands cheaper ferry fares", 2026-12-03. https://example.org/articles/d-1\n'
        'English; machine translation of the Danish original, "Borgmester kræver billigere færger"\n'
        f"Document d-1, statement d-1-s1, claim c-1. {URL}#statement=d-1-s1&snapshot={OWN}")
    assert source["citation"]["original"].startswith('"Borgmester Mette Holm kræver, at færgetaksterne sænkes')
    assert "\nDanish\n" in source["citation"]["original"]


def test_a_document_in_english_has_no_original(chest):
    source = chest.statement_source("d-3-s1")["source"]
    assert source["original"] is None and source["citation"]["original"] is None
    assert source["text"]["machine_translation"] is False


def test_statements_in_no_claim(chest):
    for sid, status in (("d-2-s2", "set-aside"), ("d-3-s2", "claim-rejected")):
        answer = chest.statement_source(sid)
        assert answer["claim"] is None and answer["actor"] is None
        assert answer["statement"]["claim_status"] == status
        assert "claim " not in answer["source"]["citation"]["text"].splitlines()[-1]


def test_full_text_false_cuts_to_the_context(chest):
    text = chest.statement_source("d-1-s3", full_text=False)["source"]["text"]
    assert "full_text" not in text
    assert text["context"].startswith("She says") and text["context"].endswith("rising fuel prices.")
    assert text["context_start"] == chest.documents["d-1"]["text"].index("She says")


def test_snapshot_warning(chest):
    assert "snapshot_warning" not in chest.claim_sources("c-1", snapshot=OWN)
    assert "snapshot_warning" not in chest.claim_sources("c-1")
    assert "another revision" in chest.claim_sources("c-1", snapshot="ferry-fares_20261214T100000Z")["snapshot_warning"]
    assert "another snapshot" in chest.claim_sources("c-1", snapshot="ferry-fares_20270101T000000Z")["snapshot_warning"]


def test_unknown_ids(chest):
    with pytest.raises(LookupError, match="no claim has the id 'c-9'"):
        chest.claim_sources("c-9")
    with pytest.raises(LookupError, match="no statement"):
        chest.statement_source("nope")
    with pytest.raises(LookupError, match="holds only the documents with statements"):
        chest.document("d-4")


def test_document(chest):
    answer = chest.document("d-1")
    assert answer["statements"] == ["d-1-s1", "d-1-s2", "d-1-s3"]
    assert answer["original"]["full_text"].startswith("Ærø, 3. december.")
    assert answer["chest_link"] == f"{URL}#document=d-1&snapshot={OWN}"


def test_no_notice_on_a_public_chest(tmp_path):
    data, _ = build(open_bundle(copy_bundle(tmp_path, edit=all_public)))
    answer = Chest(data, URL).claim_sources("c-1")
    assert answer["sharing"] == "public" and "notice" not in answer
