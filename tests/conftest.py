"""Shared fixtures: the test bundles, and chests built from them, locked and in clear."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from source_chest import chestfile
from source_chest.answers import Chest
from source_chest.bundle import open_bundle
from source_chest.chest import build

DATA = Path(__file__).parent / "data"
FERRY = DATA / "ferry-fares"
SWISS = DATA / "swiss-dailies"
PASSWORD = "correct horse battery"


@pytest.fixture
def ferry() -> Path:
    return FERRY


@pytest.fixture
def chest_data() -> dict:
    chest, _ = build(open_bundle(FERRY))
    return chest


@pytest.fixture
def chest(chest_data) -> Chest:
    return Chest(chest_data, "https://chests.example.org/ferry.chest.html")


@pytest.fixture
def password_file(tmp_path) -> Path:
    path = tmp_path / "password.txt"
    path.write_text(PASSWORD + "\n", encoding="utf-8")
    return path


@pytest.fixture
def locked_file(tmp_path, chest_data) -> Path:
    path = tmp_path / "ferry.chest.html"
    chestfile.write(chest_data, path, PASSWORD)
    return path


@pytest.fixture
def clear_file(tmp_path, chest_data) -> Path:
    path = tmp_path / "ferry-clear.chest.html"
    chestfile.write(chest_data, path, None)
    return path


def copy_bundle(tmp_path: Path, source: Path = FERRY, edit=None) -> Path:
    """A copy of a test bundle, its descriptor changed by edit(descriptor) when given."""
    target = tmp_path / source.name
    shutil.copytree(source, target)
    if edit:
        path = target / "datapackage.json"
        descriptor = json.loads(path.read_text(encoding="utf-8"))
        edit(descriptor)
        path.write_text(json.dumps(descriptor, ensure_ascii=False), encoding="utf-8")
    return target


def all_public(descriptor: dict) -> None:
    for resource in descriptor["resources"]:
        for field in resource["schema"]["fields"]:
            field["sharing"] = "public"
