"""The page, in a headless browser (README, "The page"): unlocking, opening an item by its link, the highlights,
copying with citation, the snapshot check, and the browser's encryption matching Python's.

Needs Playwright's Chromium (`uv run playwright install chromium`). The tests are skipped without it, except in
continuous integration (CI set), where they must run.
"""

from __future__ import annotations

import base64
import os

import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from conftest import PASSWORD
from source_chest import crypto
from source_chest.answers import Chest

OWN = "ferry-fares_20261214T100000Z_r1"

playwright_api = pytest.importorskip("playwright.sync_api")


@pytest.fixture(scope="module")
def browser():
    try:
        with playwright_api.sync_playwright() as p:
            b = p.chromium.launch()
            yield b
            b.close()
    except playwright_api.Error as e:
        if os.environ.get("CI"):
            raise
        pytest.skip(f"no browser for the page tests: {e}")


@pytest.fixture
def page(browser):
    context = browser.new_context(viewport={"width": 1300, "height": 900})
    p = context.new_page()
    p.errors = []
    p.on("pageerror", lambda e: p.errors.append(str(e)))
    yield p
    assert p.errors == []
    context.close()


def unlock(page, password=PASSWORD):
    page.fill("#password", password)
    page.click("#lock button")


def test_locked_page_shows_only_its_meta(page, locked_file):
    page.goto(locked_file.as_uri())
    assert page.text_content("#corpus-title") == "Island ferry fares (invented)"
    assert page.text_content("#chest-identity") == OWN
    assert page.text_content("#chest-sharing") == "Restricted: for the team only"
    assert page.is_visible("#lock") and not page.is_visible("#entry")
    unlock(page, "not the password")
    page.wait_for_function("document.getElementById('lock-message').textContent === 'Wrong password.'")
    unlock(page)
    page.wait_for_selector("body[data-state=open]")
    assert "4 claims" in page.text_content("#view")


def test_claim_by_link(page, locked_file, chest_data):
    page.goto(f"{locked_file.as_uri()}#claim=c-1&snapshot={OWN}")
    unlock(page)
    page.wait_for_selector(".claim-text")
    assert page.text_content(".claim-text") == "Ferry fares to the island should fall from the new year."
    assert page.locator(".statements li").count() == 2
    assert page.get_attribute(".statements li.selected", "data-id") == "d-1-s1"
    assert page.text_content("#banner") == ""
    chest = Chest(chest_data, locked_file.as_uri())
    source = chest.statement_source("d-1-s1")["source"]
    assert page.text_content("[data-side=text] mark") == source["text"]["excerpt"]
    assert page.text_content("[data-side=original] mark") == source["original"]["excerpt"]
    assert "machine translation" in page.text_content("[data-side=text] h3")
    assert "approximate" in page.text_content("[data-side=original] h3")
    page.click(".statements li[data-id=d-2-s1]")
    assert page.text_content("[data-side=text] mark") == "Mette Holm on Thursday repeated her demand for lower ferry fares."


def test_highlight_after_a_character_outside_the_bmp(page, clear_file, chest_data):
    """🚢 is one code point and two UTF-16 units: the page must convert the offsets."""
    page.goto(f"{clear_file.as_uri()}#statement=d-1-s2&snapshot={OWN}")
    page.wait_for_selector("[data-side=text] mark")
    expected = Chest(chest_data, "").statement_source("d-1-s2")["source"]["text"]["excerpt"]
    assert page.text_content("[data-side=text] mark") == expected


def test_copy_with_citation_matches_the_server(page, clear_file, chest_data):
    page.goto(f"{clear_file.as_uri()}#statement=d-1-s1&snapshot={OWN}")
    page.wait_for_selector("[data-side=text] mark")
    source = Chest(chest_data, clear_file.as_uri()).statement_source("d-1-s1")["source"]
    page.click("[data-side=text] .copy-excerpt")
    assert page.evaluate("window.__lastCopied") == source["citation"]["text"]
    page.click("[data-side=original] .copy-excerpt")
    assert page.evaluate("window.__lastCopied") == source["citation"]["original"]


def test_copy_selection(page, clear_file):
    page.goto(f"{clear_file.as_uri()}#document=d-3&snapshot={OWN}")
    page.wait_for_selector(".pane-text")
    page.click("[data-side=text] .copy-selection")
    assert "Select text in this pane first" in page.text_content("[data-side=text] .status")
    page.evaluate("""() => {
        const t = document.querySelector('[data-side=text] .pane-text').firstChild;
        const r = document.createRange(); r.setStart(t, 0); r.setEnd(t, 10);
        getSelection().removeAllRanges(); getSelection().addRange(r);
    }""")
    page.click("[data-side=text] .copy-selection")
    copied = page.evaluate("window.__lastCopied")
    assert copied.startswith('"Copenhagen"\nNordic Shipping Review, "Ferry operators defend island fares"')
    assert copied.endswith(f"Document d-3. {clear_file.as_uri()}#document=d-3&snapshot={OWN}")


def test_snapshot_check(page, clear_file):
    base = clear_file.as_uri()
    page.goto(f"{base}#claim=c-1&snapshot=ferry-fares_20270101T000000Z")
    page.wait_for_selector(".banner.warning")
    assert "another snapshot" in page.text_content("#banner") and page.text_content("#view") == ""
    page.click(".banner button")
    page.wait_for_selector(".claim-text")
    page.goto(f"{base}#claim=c-2&snapshot=ferry-fares_20261214T100000Z")
    page.wait_for_selector(".banner.note")
    assert "another revision" in page.text_content("#banner") and page.is_visible(".claim-text")
    page.goto(f"{base}#claim=c-3")
    page.wait_for_selector(".banner.note")
    assert "couldn't be checked" in page.text_content("#banner")


def test_entry_box(page, clear_file):
    page.goto(clear_file.as_uri())
    page.wait_for_selector("body[data-state=open]")
    page.fill("#entry-input", "d-3-s2")
    page.press("#entry-input", "Enter")
    page.wait_for_selector(".statement-box")
    assert "its claim was left out of the bundle" in page.text_content("#view")
    assert page.text_content("#banner") == ""  # the box adds the chest's own snapshot
    page.fill("#entry-input", "zzz")
    page.press("#entry-input", "Enter")
    assert "No claim, statement or document has the id “zzz”" in page.text_content("#view")
    page.fill("#entry-input", f"https://elsewhere.example/x.chest.html#claim=c-4&snapshot={OWN}")
    page.press("#entry-input", "Enter")
    page.wait_for_selector(".claim-text")
    assert "match what the routes cost" in page.text_content(".claim-text")
    assert page.locator("[data-side=original]").count() == 0 and page.locator(".panes.one").count() == 1


def test_document_view(page, clear_file):
    page.goto(f"{clear_file.as_uri()}#document=d-1&snapshot={OWN}")
    page.wait_for_selector(".pane-text")
    assert page.locator(".pane-text").count() == 2 and page.locator("mark").count() == 0
    assert "Borgmester kræver billigere færger" in page.text_content(".document-head")


def test_panes_scroll_together(page, clear_file):
    page.goto(f"{clear_file.as_uri()}#document=d-1&snapshot={OWN}")
    page.wait_for_selector(".pane-text")
    page.add_style_tag(content=".pane-text { max-height: 3.5em !important; }")
    moved = page.evaluate("""async () => {
        const [a, b] = document.querySelectorAll('.pane-text');
        a.scrollTop = 0; b.scrollTop = 0;
        await new Promise(r => setTimeout(r, 50));
        a.scrollTop = 40;
        await new Promise(r => setTimeout(r, 100));
        const tied = b.scrollTop;
        document.querySelector('input.sync').click();
        a.scrollTop = 0;
        await new Promise(r => setTimeout(r, 100));
        return [tied, b.scrollTop];
    }""")
    assert moved[0] > 0 and moved[1] == moved[0]


def test_the_browser_encrypts_as_python_does(page, clear_file):
    page.goto(clear_file.as_uri())
    salt, nonce, iterations = b"0123456789abcdef", b"nonce-12byte", 1000
    js = page.evaluate("""async ([salt, nonce, iterations]) => {
        const b = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
        const base = await crypto.subtle.importKey('raw', new TextEncoder().encode('pässword éé'.normalize('NFC')),
            'PBKDF2', false, ['deriveKey']);
        const key = await crypto.subtle.deriveKey({name: 'PBKDF2', salt: b(salt), iterations, hash: 'SHA-256'},
            base, {name: 'AES-GCM', length: 256}, false, ['encrypt']);
        const ct = new Uint8Array(await crypto.subtle.encrypt({name: 'AES-GCM', iv: b(nonce)}, key,
            new TextEncoder().encode('hello chest')));
        return btoa(String.fromCharCode(...ct));
    }""", [base64.b64encode(salt).decode(), base64.b64encode(nonce).decode(), iterations])
    key = crypto._key("pässword éé", salt, iterations)
    assert base64.b64decode(js) == AESGCM(key).encrypt(nonce, b"hello chest", None)
    lock = {"salt": base64.b64encode(salt).decode(), "nonce": base64.b64encode(nonce).decode(), "iterations": iterations}
    assert crypto.decrypt(lock, base64.b64decode(js), "pässword éé") == b"hello chest"
