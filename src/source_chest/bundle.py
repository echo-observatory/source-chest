"""Read a snapshot bundle of specification 2.x, as a zip or a folder: its descriptor and its four standard tables.

Cells are read as strings, an empty cell as None (specification, section 3.2). The bundle is assumed valid: its
producer runs the reference validator. Nothing under reports/ is read.
"""

from __future__ import annotations

import csv
import io
import json
import sys
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

SUPPORTED_MAJOR = "2"
STANDARD = ("source_documents", "inferred_actors", "inferred_statements", "inferred_claims")


class BundleError(Exception):
    """The input is not a bundle the chest can be built from."""


@dataclass
class Bundle:
    path: Path
    descriptor: dict
    _zip: zipfile.ZipFile | None = None
    _tables: dict[str, list[dict[str, str | None]]] = field(default_factory=dict)

    @property
    def snapshot(self) -> dict:
        return self.descriptor.get("snapshot") or {}

    def resource(self, name: str) -> dict | None:
        return next((r for r in self.descriptor.get("resources") or [] if r.get("name") == name), None)

    def field_names(self, name: str) -> set[str]:
        fields = ((self.resource(name) or {}).get("schema") or {}).get("fields") or []
        return {f.get("name") for f in fields if isinstance(f, dict)}

    def field(self, resource: str, name: str) -> dict | None:
        fields = ((self.resource(resource) or {}).get("schema") or {}).get("fields") or []
        return next((f for f in fields if isinstance(f, dict) and f.get("name") == name), None)

    def read_text(self, name: str) -> str:
        try:
            if self._zip is None:
                return (self.path / name).read_text(encoding="utf-8")
            return self._zip.read(name).decode("utf-8")
        except (FileNotFoundError, KeyError):
            raise BundleError(f"{self.path.name} has no {name}") from None

    def table(self, name: str) -> list[dict[str, str | None]]:
        """The rows of a standard table, every cell a string, an empty cell None."""
        if name not in self._tables:
            text = self.read_text(f"data/{name}.csv")
            rows = csv.DictReader(io.StringIO(text, newline=""))
            self._tables[name] = [{k: (v if v != "" else None) for k, v in row.items()} for row in rows]
        return self._tables[name]

    @property
    def revision(self) -> int:
        revisions = self.snapshot.get("revisions") or []
        return int(revisions[-1].get("revision")) if revisions else 0

    @property
    def identity(self) -> str:
        """The snapshot identity: the bundle's recommended file name without .zip (specification, section 3.1)."""
        created = str(self.descriptor.get("created") or "").replace("-", "").replace(":", "")
        base = f"{self.descriptor.get('name')}_{created}"
        return f"{base}_r{self.revision}" if self.revision else base


def open_bundle(path: str | Path) -> Bundle:
    path = Path(path)
    if path.is_dir():
        zipped = None
    elif zipfile.is_zipfile(path):
        zipped = zipfile.ZipFile(path)
    else:
        raise BundleError(f"{path.name} is neither a folder nor a zip file")
    csv.field_size_limit(sys.maxsize)
    bundle = Bundle(path=path, descriptor={}, _zip=zipped)
    try:
        bundle.descriptor = json.loads(bundle.read_text("datapackage.json"))
    except json.JSONDecodeError as e:
        raise BundleError(f"datapackage.json is not valid JSON: {e}") from None

    spec = str(bundle.snapshot.get("spec_version", ""))
    if spec.split(".")[0] != SUPPORTED_MAJOR:
        raise BundleError(f"unsupported snapshot spec_version {spec!r}; source-chest reads 2.x"
                          + (": assemble the bundle again with obs-corpus-assembler" if spec.startswith("1.") else ""))
    for name in STANDARD:
        if bundle.resource(name) is None:
            raise BundleError(f"the bundle declares no resource {name!r}")
    return bundle
