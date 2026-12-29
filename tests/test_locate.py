"""Locating the excerpt (README, "Locating the excerpt")."""

from __future__ import annotations

from source_chest.locate import context, locate


def doc(text, original=None):
    return {"text": text, "original_text": original, "translation_status": "translated" if original else None}


def stmt(start, end, length):
    return {"char_start": start, "char_end": end, "source_text_length": length}


def test_english_excerpt_is_exact():
    assert locate(stmt(4, 9, 15), doc("abc hello world")) == {"text": [4, 9], "text_approximate": False,
                                                              "original": None}


def test_english_excerpt_loses_white_space_at_its_edges():
    assert locate(stmt(3, 12, 15), doc("ab\n hello\n\nxyz"))["text"] == [4, 9]


def test_original_span_is_scaled_by_the_lengths():
    text, original = "a" * 100, "b" * 200
    assert locate(stmt(10, 30, 100), doc(text, original))["original"] == [20, 60]


def test_original_span_rounds_half_up_and_clamps():
    assert locate(stmt(1, 3, 4), doc("abcd", "xyzuvw"))["original"] == [2, 5]  # 1.5 → 2, 4.5 → 5
    assert locate(stmt(0, 4, 4), doc("abcd", "xy"))["original"] == [0, 2]


def test_original_span_keeps_at_least_one_character():
    assert locate(stmt(5, 6, 100), doc("a" * 100, "xyz"))["original"] == [0, 1]


def test_original_span_loses_white_space_at_its_edges():
    assert locate(stmt(0, 5, 10), doc("aaaaaaaaaa", "\nbbb ccc\n "))["original"] == [1, 4]


def test_a_changed_text_is_rescaled_and_approximate():
    located = locate(stmt(10, 20, 100), doc("x" * 50))
    assert located == {"text": [5, 10], "text_approximate": True, "original": None}


def test_no_original_unless_translated():
    d = {"text": "abcd", "original_text": "efgh", "translation_status": "passed-on"}
    assert locate(stmt(0, 2, 4), d)["original"] is None


def test_the_test_bundle(chest_data):
    texts = {d["id"]: d for d in chest_data["documents"]}
    s2 = chest_data["statements"][1]
    d1 = texts["d-1"]
    a, b = s2["located"]["text"]
    assert d1["text"][a:b].startswith("She says that the high prices")
    oa, ob = s2["located"]["original"]
    # approximate: here it starts one character into "Hun", and still covers the passage
    assert "siger, at de høje priser holder pendlere væk fra øen" in d1["original_text"][oa:ob]
    assert abs(oa - d1["original_text"].index("Hun siger")) <= 5


def test_context_is_the_paragraphs_around_the_span():
    text = "one\n\ntwo\n\nthree\n\nfour\n\nfive"
    start = text.index("three")
    assert context(text, [start, start + 5]) == (text.index("two"), "two\n\nthree\n\nfour")
    assert context(text, [0, 3]) == (0, "one\n\ntwo")
    assert context(text, [text.index("two"), text.index("four") + 2]) == (0, text[:text.index("five") + 4])
