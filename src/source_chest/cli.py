"""Command line: build a chest, serve it over MCP, or show an answer as JSON (README, "Commands")."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import chestfile, crypto
from .answers import Chest
from .bundle import BundleError, open_bundle
from .chest import build

PASSWORD_ENV = "SOURCE_CHEST_PASSWORD"


class Refused(Exception):
    """The command can't do what it was asked."""


def read_password(path: str | None) -> str | None:
    """The password from --password-file, else from SOURCE_CHEST_PASSWORD; None when neither is given."""
    if path:
        try:
            text = Path(path).read_text(encoding="utf-8")
        except OSError as e:
            raise Refused(f"can't read the password file: {e.strerror}") from None
        password = text.rstrip("\r\n")
    else:
        password = os.environ.get(PASSWORD_ENV)
    return password or None


def cmd_build(args) -> int:
    out = Path(args.chest)
    if out.exists() and not args.force:
        raise Refused(f"{out.name} exists: give --force to replace it")
    try:
        bundle = open_bundle(args.bundle)
    except BundleError as e:
        raise Refused(str(e)) from None
    chest, warnings = build(bundle)
    restricted = chest["sharing"] == "restricted"
    lock = args.encrypt if args.encrypt is not None else restricted
    password = None
    if lock:
        password = read_password(args.password_file)
        if password is None:
            raise Refused(("the chest is restricted, so it is locked: " if restricted and args.encrypt is None else "")
                          + f"give its password with --password-file or {PASSWORD_ENV}"
                          + (", or --no-encrypt to write it in clear" if restricted else ""))
        if len(password) < crypto.MIN_PASSWORD_LENGTH:
            raise Refused(f"the password must have at least {crypto.MIN_PASSWORD_LENGTH} characters")
    elif restricted:
        warnings.append("the chest is restricted and written in clear (--no-encrypt): anyone with the file can read it")
    out.parent.mkdir(parents=True, exist_ok=True)
    chestfile.write(chest, out, password)
    for w in warnings:
        print(f"source-chest: warning: {w}", file=sys.stderr)
    size = out.stat().st_size
    print(f"{out.name}: {chest['sharing']}, {'locked' if lock else 'in clear'}, {len(chest['claims'])} claims, "
          f"{len(chest['statements'])} statements, {len(chest['documents'])} documents, {size / 1e6:.1f} MB")
    if restricted:
        print(f"source-chest: fields that make the chest restricted: {', '.join(chest['restricted_fields'])}",
              file=sys.stderr)
    return 0


def load(path: str, password_file: str | None, chest_url: str | None = None) -> Chest:
    file = Path(path)
    try:
        meta, _ = chestfile.read_meta(file)
        password = read_password(password_file) if meta.get("lock") else None
        data = chestfile.read(file, password)
    except (chestfile.ChestFileError, crypto.WrongPassword) as e:
        raise Refused(str(e)) from None
    return Chest(data, chest_url or file.resolve().as_uri())


def cmd_mcp(args) -> int:
    from .server import serve  # noqa: PLC0415 (the MCP SDK is only needed here)

    serve(load(args.chest, args.password_file, args.chest_url))
    return 0


def cmd_show(args) -> int:
    chest = load(args.chest, args.password_file)
    try:
        if args.kind == "claim":
            answer = chest.claim_sources(args.id, args.snapshot, not args.no_full_text)
        elif args.kind == "statement":
            answer = chest.statement_source(args.id, args.snapshot, not args.no_full_text)
        else:
            answer = chest.document(args.id, args.snapshot)
    except LookupError as e:
        raise Refused(str(e)) from None
    print(json.dumps(answer, ensure_ascii=False, indent=2))
    return 0


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="source-chest", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)

    b = sub.add_parser("build", help="build a chest from a snapshot bundle")
    b.add_argument("bundle", help="a snapshot bundle of specification 2.x, as a zip or a folder")
    b.add_argument("chest", help="the chest file to write, such as runs/<snapshot identity>.chest.html")
    lock = b.add_mutually_exclusive_group()
    lock.add_argument("--encrypt", dest="encrypt", action="store_true", default=None,
                      help="lock the chest (the default when it is restricted)")
    lock.add_argument("--no-encrypt", dest="encrypt", action="store_false",
                      help="write the chest in clear (the default when it is public)")
    b.add_argument("--password-file", help=f"a file holding the password; else {PASSWORD_ENV}")
    b.add_argument("--force", action="store_true", help="replace the chest file if it exists")
    b.set_defaults(run=cmd_build)

    m = sub.add_parser("mcp", help="serve a chest to an AI app, over MCP on stdio")
    m.add_argument("chest", help="the chest file")
    m.add_argument("--password-file", help=f"a file holding the password of a locked chest; else {PASSWORD_ENV}")
    m.add_argument("--chest-url", help="the URL the answers link to; the chest file on disk by default")
    m.set_defaults(run=cmd_mcp)

    s = sub.add_parser("show", help="print a tool's answer as JSON")
    s.add_argument("chest", help="the chest file")
    s.add_argument("kind", choices=["claim", "statement", "document"])
    s.add_argument("id")
    s.add_argument("--snapshot", help="the snapshot identity the id comes from, checked against the chest's")
    s.add_argument("--no-full-text", action="store_true", help="cut each text to the paragraphs around the excerpt")
    s.add_argument("--password-file", help=f"a file holding the password of a locked chest; else {PASSWORD_ENV}")
    s.set_defaults(run=cmd_show)
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        return args.run(args)
    except Refused as e:
        print(f"source-chest: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
