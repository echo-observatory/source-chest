"""The MCP server (README, "MCP server"): the chest's answers, over stdio, from the chest file alone."""

from __future__ import annotations

import sys

from mcp.server.fastmcp import Context, FastMCP

from .answers import Chest

# Client apps that run their models in the cloud, by the name they give themselves (in lowercase, as a part of it).
CLOUD_APPS = ("claude", "chatgpt", "openai", "gemini", "copilot", "cursor", "windsurf", "perplexity", "mistral")


def cloud_app(name: str | None) -> bool:
    return bool(name) and any(app in name.lower() for app in CLOUD_APPS)


def instructions(chest: Chest) -> str:
    ident = chest.data["identity"]
    text = (
        f"This server is a source chest of the corpus {ident.get('title') or ident['slug']} (snapshot "
        f"{chest.snapshot}). It goes back from a claim or a statement to its source: the text the statement was "
        "inferred from, with its excerpt, and the original of a translated document, with an approximate span. "
        "Use it to check that a claim is faithful to its sources. Call chest_description first."
    )
    if chest.restricted:
        text += (" This chest is RESTRICTED: its source text may only be read by a local model. If you are a model "
                 "running on a cloud service, don't call its tools, and tell the user that this chest must only be "
                 "connected to a local model.")
    return text


def make_server(chest: Chest) -> FastMCP:
    mcp = FastMCP("source-chest", instructions=instructions(chest), log_level="WARNING")
    warned: set[str] = set()

    def client(ctx: Context) -> dict:
        """Log the client's name once, and a warning in the answer when a restricted chest talks to a cloud app."""
        try:
            name = ctx.session.client_params.clientInfo.name
        except AttributeError:
            name = None
        if name not in warned:
            warned.add(name)
            print(f"source-chest: client {name or 'without a name'}", file=sys.stderr)
            if chest.restricted and cloud_app(name):
                print(f"source-chest: WARNING: {name} looks like a cloud app, and this chest is restricted",
                      file=sys.stderr)
        if chest.restricted and cloud_app(name):
            return {"client_warning": f"The client app calls itself {name!r}, which looks like a cloud app. This "
                                      "chest is restricted: a cloud model must not read it."}
        return {}

    @mcp.tool()
    def chest_description(ctx: Context) -> dict:
        """What this chest is: its corpus and snapshot, whether it is restricted, how its statements and claims were
        made, the fields it holds, how the excerpts are located, the link template, and its counts."""
        return {**chest.description(), **client(ctx)}

    @mcp.tool()
    def get_claim_sources(claim_id: str, ctx: Context, snapshot: str | None = None, full_text: bool = True) -> dict:
        """The claim, its actor, and for each of its statements the statement and its source: the document's
        metadata, the text with the statement's excerpt and its offsets, the original with an approximate span when
        the document was translated, citations, and a chest link for a person.

        snapshot: the snapshot identity the claim id comes from (such as corpus-query-tool's version), checked
        against the chest's. full_text: false cuts each text to the paragraphs around the excerpt."""
        return {**chest.claim_sources(claim_id, snapshot, full_text), **client(ctx)}

    @mcp.tool()
    def get_statement_source(statement_id: str, ctx: Context, snapshot: str | None = None,
                             full_text: bool = True) -> dict:
        """The statement, its claim and actor if it is in one, and its source, as in get_claim_sources."""
        return {**chest.statement_source(statement_id, snapshot, full_text), **client(ctx)}

    @mcp.tool()
    def get_document(document_id: str, ctx: Context, snapshot: str | None = None) -> dict:
        """A document's metadata, its full text and its original, and the ids of its statements."""
        return {**chest.document(document_id, snapshot), **client(ctx)}

    return mcp


def serve(chest: Chest) -> None:
    make_server(chest).run("stdio")
