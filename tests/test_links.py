"""Chest links and the snapshot check (README, "Links")."""

from __future__ import annotations

from source_chest.links import check, encode, link


def test_encoding_keeps_only_unreserved_characters():
    assert encode("a-Z_0.9~") == "a-Z_0.9~"
    assert encode("d 1/s#2&x=ø!'()*") == "d%201%2Fs%232%26x%3D%C3%B8%21%27%28%29%2A"


def test_link():
    assert (link("https://h.example/c.chest.html", "claim", "c 1", "s_20261214T100000Z_r1")
            == "https://h.example/c.chest.html#claim=c%201&snapshot=s_20261214T100000Z_r1")
    assert link("file:///x/c.chest.html#old", "document", "d-1", None) == "file:///x/c.chest.html#document=d-1"


def test_check():
    own = "ferry-fares_20261214T100000Z_r1"
    assert check(own, own) == "same"
    assert check("ferry-fares_20261214T100000Z", own) == "revision"
    assert check("ferry-fares_20261214T100000Z_r3", own) == "revision"
    assert check("ferry-fares_20261215T100000Z_r1", own) == "other"
    assert check("other_corpus_20261214T100000Z_r1", own) == "other"
    assert check("nonsense", own) == "other"
    assert check(None, own) == "unchecked"


def test_a_slug_with_underscores():
    assert check("my_corpus_20261214T100000Z", "my_corpus_20261214T100000Z_r2") == "revision"
