"""What goes into a chest, what stays out, and whether it is restricted (README, "The chest")."""

from __future__ import annotations

import pytest
from obs_corpus_snapshot import validate

from conftest import FERRY, SWISS, all_public, copy_bundle
from source_chest import chest as chest_module
from source_chest.bundle import BundleError, open_bundle
from source_chest.chest import FIELDS, build


def test_the_test_bundles_are_valid():
    for path in (FERRY, SWISS):
        report = validate(path, strict=True, allow=["statement-set-aside", "statement-claim-rejected"])
        assert report.valid, [i.code for i in report.errors]


def test_identity(chest_data):
    assert chest_data["identity"] == {
        "slug": "ferry-fares", "title": "Island ferry fares (invented)", "created": "2026-12-14T10:00:00Z",
        "revision": 1, "spec_version": "2.1.0", "snapshot": "ferry-fares_20261214T100000Z_r1",
    }


def test_identity_without_revisions(tmp_path):
    bundle = copy_bundle(tmp_path, edit=lambda d: d["snapshot"].pop("revisions"))
    chest, _ = build(open_bundle(bundle))
    assert chest["identity"]["snapshot"] == "ferry-fares_20261214T100000Z"
    assert chest["identity"]["revision"] == 0


def test_only_the_fixed_fields_go_in(chest_data):
    for key, resource in (("claims", "inferred_claims"), ("actors", "inferred_actors")):
        assert all(list(row) == FIELDS[resource] for row in chest_data[key])
    assert all(list(s) == FIELDS["inferred_statements"] + ["located"] for s in chest_data["statements"])
    extra = ["language_name", "original_language_name", "citation"]
    assert all(list(d) == FIELDS["source_documents"] + extra for d in chest_data["documents"])
    declared = set(chest_data["descriptions"]["fields"])
    assert "source_documents.main_point" not in declared and "inferred_statements.inference_tool" not in declared


def test_all_statements_and_only_documents_with_statements(chest_data):
    assert [s["id"] for s in chest_data["statements"]] == [
        "d-1-s1", "d-1-s2", "d-1-s3", "d-2-s1", "d-2-s2", "d-3-s1", "d-3-s2"]
    assert [d["id"] for d in chest_data["documents"]] == ["d-1", "d-2", "d-3"]


def test_values_are_typed(chest_data):
    s = chest_data["statements"][1]
    assert isinstance(s["char_start"], int) and s["raw_actor_aliases"] == ["She", "Mette Holm"]
    assert chest_data["statements"][4]["claim_id"] is None


def test_a_conventional_field_not_declared_is_null(tmp_path):
    def drop_text_short(d):
        claims = next(r for r in d["resources"] if r["name"] == "inferred_claims")
        claims["schema"]["fields"] = [f for f in claims["schema"]["fields"] if f["name"] != "text_short"]

    bundle = copy_bundle(tmp_path, edit=drop_text_short)
    path = bundle / "data" / "inferred_claims.csv"
    lines = path.read_text(encoding="utf-8").splitlines()
    import csv, io  # noqa: E401
    rows = list(csv.reader(io.StringIO("\n".join(lines))))
    col = rows[0].index("text_short")
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows([r[:col] + r[col + 1:] for r in rows])
    path.write_text(out.getvalue(), encoding="utf-8")
    chest, _ = build(open_bundle(bundle))
    assert all(c["text_short"] is None for c in chest["claims"])
    assert "inferred_claims.text_short" not in chest["descriptions"]["fields"]


def test_restricted_when_a_kept_field_is(chest_data):
    assert chest_data["sharing"] == "restricted"
    assert chest_data["restricted_fields"] == [
        "inferred_statements.text", "source_documents.text", "source_documents.original_text"]


def test_a_field_without_label_counts_as_restricted(tmp_path):
    def unlabel(d):
        all_public(d)
        claims = next(r for r in d["resources"] if r["name"] == "inferred_claims")
        del claims["schema"]["fields"][2]["sharing"]

    chest, _ = build(open_bundle(copy_bundle(tmp_path, edit=unlabel)))
    assert chest["sharing"] == "restricted" and chest["restricted_fields"] == ["inferred_claims.text"]


def test_public_when_everything_kept_is(tmp_path):
    def public_but_main_point(d):
        all_public(d)
        docs = next(r for r in d["resources"] if r["name"] == "source_documents")
        next(f for f in docs["schema"]["fields"] if f["name"] == "main_point")["sharing"] = "restricted"

    chest, _ = build(open_bundle(copy_bundle(tmp_path, edit=public_but_main_point)))
    assert chest["sharing"] == "public" and chest["restricted_fields"] == []


def test_language_names_and_citation_heads(chest_data):
    d1, _, d3 = chest_data["documents"]
    assert (d1["language_name"], d1["original_language_name"]) == ("English", "Danish")
    assert d1["citation"]["text"] == (
        'Øposten, "Mayor demands cheaper ferry fares", 2026-12-03. https://example.org/articles/d-1\n'
        'English; machine translation of the Danish original, "Borgmester kræver billigere færger"')
    assert d1["citation"]["original"] == (
        'Øposten, "Borgmester kræver billigere færger", 2026-12-03. https://example.org/articles/d-1\nDanish')
    assert d3["citation"] == {
        "text": 'Nordic Shipping Review, "Ferry operators defend island fares", 2026-12-12. '
                "https://example.org/articles/d-3\nEnglish",
        "original": None}


def test_language_name_of_an_unknown_tag():
    assert chest_module.language_name("de-CH") == "German"
    assert chest_module.language_name("tlh") == "tlh"
    assert chest_module.language_name(None) is None


def test_a_large_chest_warns(monkeypatch):
    monkeypatch.setattr(chest_module, "RECOMMENDED_MAX_DOCUMENTS", 2)
    _, warnings = build(open_bundle(FERRY))
    assert len(warnings) == 1 and "more than the recommended maximum of 2" in warnings[0]


def test_the_example_bundle_builds():
    chest, warnings = build(open_bundle(SWISS))
    assert warnings == [] and chest["sharing"] == "restricted" and chest["claims"]


def test_a_1x_bundle_is_refused(tmp_path):
    bundle = copy_bundle(tmp_path, edit=lambda d: d["snapshot"].update(spec_version="1.3.0"))
    with pytest.raises(BundleError, match="assemble the bundle again"):
        open_bundle(bundle)


def test_a_zip_reads_as_the_folder(tmp_path):
    import shutil
    archive = shutil.make_archive(str(tmp_path / "ferry"), "zip", FERRY)
    from_zip, _ = build(open_bundle(archive))
    from_folder, _ = build(open_bundle(FERRY))
    assert from_zip == from_folder
