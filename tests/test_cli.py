"""The commands (README, "Commands")."""

from __future__ import annotations

import json

from conftest import FERRY, PASSWORD, all_public, copy_bundle
from source_chest import chestfile
from source_chest.cli import main


def run(capsys, *args):
    code = main([str(a) for a in args])
    out, err = capsys.readouterr()
    return code, out, err


def test_build_locks_a_restricted_chest(tmp_path, capsys, password_file):
    out = tmp_path / "ferry.chest.html"
    code, stdout, err = run(capsys, "build", FERRY, out, "--password-file", password_file)
    assert code == 0 and "restricted, locked, 4 claims, 7 statements, 3 documents" in stdout
    assert "source_documents.text" in err
    assert chestfile.read_meta(out)[0]["lock"] and chestfile.read(out, PASSWORD)["claims"]


def test_build_reads_the_password_from_the_environment(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("SOURCE_CHEST_PASSWORD", PASSWORD)
    out = tmp_path / "ferry.chest.html"
    assert run(capsys, "build", FERRY, out)[0] == 0
    assert chestfile.read(out, PASSWORD)["identity"]["slug"] == "ferry-fares"


def test_build_refuses_a_restricted_chest_without_password(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("SOURCE_CHEST_PASSWORD", raising=False)
    out = tmp_path / "ferry.chest.html"
    code, _, err = run(capsys, "build", FERRY, out)
    assert code == 1 and "restricted, so it is locked" in err and "--no-encrypt" in err and not out.exists()


def test_build_refuses_a_short_password(tmp_path, capsys):
    short = tmp_path / "short.txt"
    short.write_text("too short", encoding="utf-8")
    out = tmp_path / "ferry.chest.html"
    code, _, err = run(capsys, "build", FERRY, out, "--password-file", short)
    assert code == 1 and "at least 12 characters" in err and not out.exists()


def test_build_in_clear_warns_on_a_restricted_chest(tmp_path, capsys):
    out = tmp_path / "ferry.chest.html"
    code, _, err = run(capsys, "build", FERRY, out, "--no-encrypt")
    assert code == 0 and "written in clear" in err and chestfile.read_meta(out)[0]["lock"] is None


def test_a_public_chest_is_in_clear_unless_asked(tmp_path, capsys, password_file, monkeypatch):
    monkeypatch.setenv("SOURCE_CHEST_PASSWORD", PASSWORD)
    bundle = copy_bundle(tmp_path, edit=all_public)
    out = tmp_path / "public.chest.html"
    code, stdout, err = run(capsys, "build", bundle, out)
    assert code == 0 and "public, in clear" in stdout and err == ""
    code, stdout, _ = run(capsys, "build", bundle, out, "--force", "--encrypt", "--password-file", password_file)
    assert code == 0 and "public, locked" in stdout


def test_build_refuses_an_existing_output(tmp_path, capsys):
    out = tmp_path / "ferry.chest.html"
    out.write_text("x", encoding="utf-8")
    code, _, err = run(capsys, "build", FERRY, out, "--no-encrypt")
    assert code == 1 and "--force" in err and out.read_text(encoding="utf-8") == "x"


def test_build_refuses_a_1x_bundle(tmp_path, capsys):
    bundle = copy_bundle(tmp_path, edit=lambda d: d["snapshot"].update(spec_version="1.3.0"))
    code, _, err = run(capsys, "build", bundle, tmp_path / "x.chest.html", "--no-encrypt")
    assert code == 1 and "1.3.0" in err


def test_show(capsys, locked_file, password_file):
    code, stdout, _ = run(capsys, "show", locked_file, "claim", "c-1", "--password-file", password_file)
    answer = json.loads(stdout)
    assert code == 0 and [s["statement"]["id"] for s in answer["statements"]] == ["d-1-s1", "d-2-s1"]
    assert answer["chest_link"] == f"{locked_file.resolve().as_uri()}#claim=c-1&snapshot=ferry-fares_20261214T100000Z_r1"


def test_show_without_full_text_and_with_a_snapshot(capsys, clear_file):
    code, stdout, _ = run(capsys, "show", clear_file, "statement", "d-1-s2", "--no-full-text",
                          "--snapshot", "ferry-fares_20261214T100000Z")
    answer = json.loads(stdout)
    assert code == 0 and "context" in answer["source"]["text"] and "snapshot_warning" in answer


def test_show_refuses(capsys, locked_file, tmp_path, monkeypatch):
    monkeypatch.delenv("SOURCE_CHEST_PASSWORD", raising=False)
    code, _, err = run(capsys, "show", locked_file, "claim", "c-1")
    assert code == 1 and "is locked" in err
    wrong = tmp_path / "wrong.txt"
    wrong.write_text("not the password at all", encoding="utf-8")
    code, _, err = run(capsys, "show", locked_file, "claim", "c-1", "--password-file", wrong)
    assert code == 1 and "wrong password" in err
    monkeypatch.setenv("SOURCE_CHEST_PASSWORD", PASSWORD)
    code, _, err = run(capsys, "show", locked_file, "document", "d-4")
    assert code == 1 and "only the documents with statements" in err
