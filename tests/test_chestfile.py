"""The chest file and its lock (README, "Outputs" and "Lock")."""

from __future__ import annotations

import base64

import pytest

from conftest import PASSWORD
from source_chest import chestfile, crypto


def test_encryption_round_trip():
    lock, ciphertext = crypto.encrypt(b"some text", "a long password")
    assert lock["iterations"] == 600_000 and len(base64.b64decode(lock["salt"])) == 16
    assert len(base64.b64decode(lock["nonce"])) == 12
    assert crypto.decrypt(lock, ciphertext, "a long password") == b"some text"
    with pytest.raises(crypto.WrongPassword):
        crypto.decrypt(lock, ciphertext, "another password")


def test_passwords_are_normalised():
    lock, ciphertext = crypto.encrypt(b"x", "caf\u00e9 au lait!!")
    assert crypto.decrypt(lock, ciphertext, "cafe\u0301 au lait!!") == b"x"


def test_salt_and_nonce_differ_each_time():
    a, _ = crypto.encrypt(b"x", PASSWORD)
    b, _ = crypto.encrypt(b"x", PASSWORD)
    assert a["salt"] != b["salt"] and a["nonce"] != b["nonce"]


def test_locked_file_round_trip(locked_file, chest_data):
    meta, _ = chestfile.read_meta(locked_file)
    assert meta["lock"]["cipher"] == "AES-256-GCM"
    assert chestfile.read(locked_file, PASSWORD) == chest_data
    with pytest.raises(crypto.WrongPassword):
        chestfile.read(locked_file, "not the password")
    with pytest.raises(chestfile.ChestFileError, match="is locked"):
        chestfile.read(locked_file, None)


def test_locked_file_shows_nothing_but_its_meta(locked_file, chest_data):
    html = locked_file.read_text(encoding="utf-8")
    for d in chest_data["documents"]:
        assert d["title"] not in html
    for s in chest_data["statements"]:
        assert s["text"] not in html
    meta, _ = chestfile.read_meta(locked_file)
    assert set(meta) == {"format", "format_version", "tool", "identity", "sharing", "lock"}
    assert "Island ferry fares (invented)" in html


def test_clear_file_round_trip(clear_file, chest_data):
    assert chestfile.read_meta(clear_file)[0]["lock"] is None
    assert chestfile.read(clear_file, None) == chest_data


def test_the_page_is_one_file(clear_file):
    html = clear_file.read_text(encoding="utf-8")
    assert "<link" not in html and "src=" not in html.split('id="chest-data"')[0]
    assert "@font-face" in html and "Copy excerpt with citation" in html


def test_meta_cannot_close_its_script(tmp_path, chest_data):
    chest_data["identity"]["title"] = "</script><b>x</b> & more"
    path = tmp_path / "odd.chest.html"
    chestfile.write(chest_data, path, None)
    html = path.read_text(encoding="utf-8")
    assert "</script><b>" not in html
    assert chestfile.read_meta(path)[0]["identity"]["title"] == "</script><b>x</b> & more"


def test_not_a_chest(tmp_path):
    path = tmp_path / "page.html"
    path.write_text("<html></html>", encoding="utf-8")
    with pytest.raises(chestfile.ChestFileError, match="is not a chest"):
        chestfile.read_meta(path)
