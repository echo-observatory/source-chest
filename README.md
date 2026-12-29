# source-chest

Goes back from a claim, or a statement, to the source it was inferred from: the English text with the statement's excerpt highlighted, and the source's original text beside it, with the same part highlighted approximately.
It builds a **chest** from a snapshot bundle: one HTML file for people, which an MCP server also reads for AI agents.
See the `pipeline` repo for how the components fit together.

## Purpose

An AI agent analyses a corpus's public claims through `corpus-query-tool`.
Some claims matter more than others to the analysis, and a claim may not be faithful to its source: an analyst of the team checks those claims against the source, and copies passages from it into a ledger of quotes, for a paper's body or appendices.
The chest takes the analyst from the claim to the source, and points at the part to read first.
The analyst may also ask an AI to check faithfulness; the chest answers it with the same content, as JSON.

The chest is a separate tool because its access rights differ from the other tools'.
When the source is restricted, so is the chest: it is for the team only, and only a local model may read it.
When the source is public, anyone may use the chest, and so may a cloud AI.
Managing access is the team's job: the chest can't enforce it, but it helps against leaks (see [Lock](#lock)).

## Inputs

A snapshot bundle of the [snapshot specification](https://github.com/echo-observatory/obs-corpus-snapshot) 2.x, as a zip or a folder.
A bundle of specification 1.x is refused: assemble it again with `obs-corpus-assembler`.
The bundle needs no `claim_map`.

The build reads `datapackage.json` and the four standard tables, never `reports/`.
It assumes the bundle is valid: its producer runs the reference validator.
It reads the sharing labels with the reference validator's helper `sharing()`, by the specification's precedence rules (section 4.6): anything unlabelled counts as restricted.

## The chest

A chest holds what it takes to go from a claim or a statement to its source, and nothing else.
The list is fixed:

| Part | What it holds |
| --- | --- |
| Identity | The corpus's slug and title, the snapshot's `created`, its last revision (0 when it has none), its specification version, and the snapshot identity (see [Links](#links)) |
| Descriptions | The corpus's `description`, `statement_inference.description` and `claim_inference.description`, and the description and sharing label of each field kept |
| Claims | All of them: `id`, `actor_id`, `text`, `text_short`, `start_date`, `end_date` |
| Actors | All of them: `id`, `canonical_name`, `kind` |
| Statements | All of them, in a claim or not: `id`, `source_document_id`, `claim_id`, `claim_status`, `text`, `char_start`, `char_end`, `source_text_length`, `raw_actor_aliases` |
| Documents | Those with at least one statement: `id`, `title`, `original_title`, `outlet`, `author`, `published_at`, `url`, `language`, `original_language`, `translation_status`, `text`, `original_text` |

A conventional field the bundle doesn't carry is null in the chest.
The build also stores what the page and the server would otherwise both compute: where each statement's excerpt is (below), each document's language names, and the bibliographic part of its citations.
Nothing else goes in: no map, no reports, no main points, no inference provenance, no articulation or context, no flex fields, no corpus attributes.

**Sharing.** A chest is **restricted** when any value it holds is: a field it keeps that is labelled `restricted`, or not labelled.
Otherwise it is **public**.
On a restricted corpus, the documents' texts and the statements make it restricted.
The page and every answer of the MCP server say which it is.

## Locating the excerpt

A statement points into its document with `char_start` and `char_end`, in Unicode code points (specification, section 3.4).

- **English:** the excerpt is `text[char_start:char_end]`, exact, since `text` is the text the statement was inferred from. If a document's `text` is no longer `source_text_length` long, both offsets are rescaled by the same ratio (section 9.1), and the excerpt is marked approximate.
- **Original:** for a translated document (`translation_status` is `translated`, with an `original_text`), the same ratio maps the excerpt into the original, clamped to its length:

  ```
  start = round(char_start × len(original_text) / source_text_length)
  end   = round(char_end   × len(original_text) / source_text_length)
  ```

  This span is always marked **approximate**: a translation's length varies along the text, so the span may start or end a sentence away from the passage it renders.
- **Not translated:** a document in English, or passed on by translation, has no original. It is shown once, as written.

Both spans leave out the white space at their edges (a line break after a sentence, for instance), which a highlight would show and a quote would carry.

The highlight is a pointer, not a boundary.
A statement is inferred in context, so what supports it may lie outside its excerpt: the excerpt is where to look first, and the full text is always there around it.

The page works with JavaScript strings, which count UTF-16 code units: it converts code-point offsets itself, so that a character outside the Basic Multilingual Plane (an emoji) doesn't shift a highlight.

## Outputs

One self-contained HTML file: the chest's data, its page and its style.
It opens offline from disk, or from any web host.
A restricted chest is hosted only behind the team's access control (the university network and a password on the folder).
Recommended name: `<snapshot identity>.chest.html`, e.g. `tv2-syd-wolves-88_20261220T165406Z_r1.chest.html`.

The data is compressed JSON in the page: encrypted when the chest is locked, in clear otherwise.
Chests hold source text: they are never committed (`runs/` and `*.chest.html` are gitignored).

### Lock

A locked chest holds its data encrypted under a password: nothing of it can be read without the password, except what the locked page shows.

- **Defaults:** a restricted chest is locked; `--no-encrypt` writes it in clear, with a warning. A public chest is in clear; `--encrypt` locks it.
- **Password:** from `--password-file`, or the environment variable `SOURCE_CHEST_PASSWORD`, never from the command line, which the shell's history would keep. At least 12 characters.
- **Encryption:** AES-256-GCM, with a key derived from the password by PBKDF2-HMAC-SHA256, 600,000 iterations, a random 16-byte salt and a random 12-byte nonce. The page decrypts in the browser, with the Web Crypto API: nothing is sent anywhere. A wrong password says so, and nothing more.
- **Before unlocking,** the page shows only the corpus's title, the snapshot identity, and that the chest is restricted to the team.
- **Unlocking** lasts as long as the page is open: following another chest link in the same tab, or pasting one into its box, doesn't ask again. A link opened in a new tab asks again.

What it protects against: a copy of the file that circulates by accident, which is then only as safe as its password.
What it doesn't: it is one password for everyone, which can't be taken back without building and handing out the chest again; whoever unlocks the chest can copy its text; and it doesn't replace the access control of the host.

### Size

A chest is meant for corpora of up to **10,000 documents**.
Above that, the build warns, with the page's size, and still writes it: the page then gets slow to open and to decrypt.

## The page

The page uses [`obs-report-style`](https://github.com/echo-observatory/obs-report-style)'s type, colours and highlights, with its stylesheet and script inlined so that the chest stays one file.
Its layout, two panes side by side, is its own: the style shapes reports, not a tool.

**Header:** the corpus's title, the snapshot identity, whether the chest is restricted or public, and an entry box.

**Entry box:** a claim id, a statement id, a document id, or a whole chest link.
An id that names items of several kinds lists them to choose from.
The fragment of the page's address (see [Links](#links)) opens an item the same way.

**Views:**

- **Claim:** the claim's text and short text, its actor (name and kind), its dates, and its statements as a list: each one's text, and its document's outlet, title and date. The first statement is selected; a click selects another. The sources of the selected statement are shown below.
- **Statement:** the view of its claim, with the statement selected. A statement in no claim shows its status (set aside, or in a claim left out of the bundle) instead of a claim. Its raw actor aliases are shown, as statement inference named the speaker.
- **Document:** the document's metadata and its texts, with nothing highlighted.

**Sources:** the document's metadata above (its title and original title, outlet, author, date, and a link to its URL), then two panes:

- **English,** on the left: the excerpt highlighted, and the pane scrolled to it. It is labelled with the text's language (*Text* when the bundle doesn't give it), and *machine translation* when the document was translated.
- **Original,** on the right, in its language: the approximate span highlighted, labelled *approximate*.

Both panes open on their highlights, and scroll together: scrolling one moves the other by the same share of its length.
A switch turns this off.
A document that wasn't translated has one pane, at full width.

**Copy with citation:** each pane has a button that copies its excerpt, and one that copies the text selected in it, each with its citation, as plain text:

```
"<the quoted text>"
<outlet>, "<title>", <published_at>. <url>
<language of the quote>[; machine translation of the <original language> original, "<original title>"]
Document <id>, statement <id>, claim <id>. <chest link>
```

A quote from the original gives its original title.
A quote from a translation says that it is a machine translation: when a paper quotes a source not in English, the original is the source's words.

**Snapshot check:** a link carries the identity of the snapshot it was made from.

- The same as the chest's: nothing to say.
- Another revision of the same snapshot: a note. Ids keep naming the same item across revisions (specification, section 4.5), but a corrective revision may have changed it.
- Another snapshot (slug or `created` differ): a warning, and the item is shown only once the reader confirms, since the id may name another item.
- No identity in the link: a note that it couldn't be checked.

## Links

A chest link names one item, in the fragment of the chest's address:

```
<chest URL>#claim=<claim id>&snapshot=<snapshot identity>
<chest URL>#statement=<statement id>&snapshot=<snapshot identity>
<chest URL>#document=<document id>&snapshot=<snapshot identity>
```

- **Chest URL:** where the chest file is, on a web host (`https://`) or on disk (`file://`).
- **Snapshot identity:** `<slug>_<created>`, followed by `_r<N>` when the bundle has revisions, with `created` written `YYYYMMDDTHHMMSSZ`: the bundle's recommended file name (specification, section 3.1), e.g. `tv2-syd-wolves-88_20261220T165406Z_r1`.
- **Encoding:** each value is percent-encoded as in the specification's link templates (section 4.4): every character but `A`–`Z`, `a`–`z`, `0`–`9`, `-`, `.`, `_` and `~`.
- **`snapshot` is optional,** but a tool that makes links should give it, so that the chest can check it.

A fragment is never sent to the server, so ids stay out of the host's logs, and the same link works from disk.

**For tools that link to a chest** (`corpus-query-tool`, `map-j`, `map-atlas`): the chest's place isn't known when they build, and it may move.
Such a tool takes the chest's URL as a setting the user can change, with a default, and fills the template:

```
{chest_url}#claim={claim_id}&snapshot={snapshot}
```

The tool fills it itself, never an AI agent, which could miscopy an id or the identity.

## MCP server

```sh
source-chest mcp <chest file> [--password-file <path>] [--chest-url <url>]
```

The server reads only the chest file, on disk: never the bundle.
A locked chest needs its password, from `--password-file` or `SOURCE_CHEST_PASSWORD`.
It speaks MCP over stdio (FastMCP).
`--chest-url` is the URL its answers link to; without it, they link to the chest file on disk.

**Tools:**

| Tool | Answers with |
| --- | --- |
| `chest_description` | The chest's identity, whether it is restricted, its descriptions, the fields it holds, how the excerpts are located, the link template, and its counts of claims, statements and documents |
| `get_claim_sources(claim_id, snapshot?, full_text = true)` | The claim and its actor, and for each of its statements, the statement and its source |
| `get_statement_source(statement_id, snapshot?, full_text = true)` | The statement, its claim and actor if any, and its source |
| `get_document(document_id, snapshot?)` | The document's metadata and its texts |

A **source** is the document's metadata; its English text, with the excerpt, its offsets, whether they are approximate, and whether the text is a machine translation; its original, with the language, the approximate span and its offsets, or null when there is none; the citations of both excerpts; and the chest link of the statement.
Offsets are in code points.
With `full_text = false`, each text is cut to its context: the paragraphs the excerpt overlaps, and one more on each side, with the offset where the context starts.

Every answer carries the snapshot identity and the chest's sharing.
When the tool was given a `snapshot` that is not the chest's, the answer carries a warning, as the page does.
An unknown id is an error that says so.

**On a restricted chest,** the server says it in its instructions, and every answer carries a notice: the text is restricted, only a local model may read it, and a model running in the cloud should stop and tell the user.
It logs the name each client app gives itself, and warns when the name is a known cloud app (Claude, ChatGPT, Gemini, Copilot, Cursor and a few others): in its log, and in every answer, as `client_warning`.
It can't do more: an app names itself, and the server can't tell which model the app runs.
Connecting a restricted chest only to a local model is the user's responsibility.

**The same answers on the command line:**

```sh
source-chest show <chest file> claim|statement|document <id> [--snapshot <identity>] [--no-full-text] [--password-file <path>]
```

prints the tool's JSON, for scripts and for checking a chest.

## Commands

```sh
source-chest build <bundle> <chest file> [--encrypt | --no-encrypt] [--password-file <path>] [--force]
source-chest mcp <chest file> [--password-file <path>] [--chest-url <url>]
source-chest show <chest file> claim|statement|document <id> [--snapshot <identity>] [--no-full-text] [--password-file <path>]
```

`build` refuses, writing nothing, with exit code 1: a bundle of specification 1.x, a locked chest without a password or with one shorter than 12 characters, and an output that exists, unless `--force`.

## Guide for analysts

For the team, step by step. No programming needed.

### Open a chest

1. Get the chest from the person who built it: a file ending in `.chest.html`, or a link to the team's host. A restricted chest stays within the team: keep it on your computer or the team's drive, and never send it outside the team or give it to a cloud AI (ChatGPT, Claude, Gemini, Copilot).
2. Open it in a web browser: double-click the file, or follow the link.
3. A locked chest asks for its password. The team gives it to you separately from the file.
4. Paste a claim id, a statement id or a chest link into the box at the top. A link from another tool, such as the map, opens the claim directly.

### Read a source

- The **left pane** is the English text. The highlight is where the statement was inferred from: read it first, then around it if you need to. What supports a statement can lie a little outside its highlight.
- The **right pane** is the original, in its language. Its highlight is an estimate: it may start or end a sentence early or late. The panes scroll together.
- A **yellow note** or a **warning** at the top means the link comes from another version of the corpus: read what it says before trusting what you see.

### Copy a quote

Select the text in a pane, then click *Copy selection with citation*, or click *Copy excerpt with citation* for the whole highlight.
Paste it into your ledger: the citation says where the quote comes from, and how to find it again in the chest.
When you quote a source not in English, quote the original: the English is a machine translation.

### Ask an AI to check a claim

The AI reads the chest through its MCP server, a small program that runs on your computer.

- **Restricted chest:** only a local model, in [LM Studio](https://lmstudio.ai/). Never a cloud AI.
- **Public chest:** any AI app that takes MCP servers, Claude Desktop included.

Once:

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/). On macOS and Linux, paste this into the Terminal:

   ```sh
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

   On Windows, paste this into PowerShell:

   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

2. Put the chest's password, if it has one, in a text file of its own, such as `chest-password.txt` next to the chest.
3. Add the server to your AI app. In LM Studio: *Program* tab, *Install*, *Edit mcp.json*. In Claude Desktop: *Settings*, *Developer*, *Edit Config*. Add this, with your own paths:

   ```json
   {
     "mcpServers": {
       "source-chest": {
         "command": "uvx",
         "args": [
           "--from", "git+https://github.com/echo-observatory/source-chest@v0.1.0",
           "source-chest", "mcp", "/path/to/the.chest.html",
           "--password-file", "/path/to/chest-password.txt"
         ]
       }
     }
   }
   ```

4. Restart the app. Ask it, for instance: *"Get the sources of claim c-123 from the chest, and tell me whether the claim is faithful to them."*

## Setup

Requires Python 3.12 and [uv](https://docs.astral.sh/uv/).

```sh
uv sync
uv run source-chest build path/to/<slug>_<created>_r<N>.zip runs/<snapshot identity>.chest.html --password-file path/to/password.txt
uv run playwright install chromium   # once, for the page's tests
uv run pytest
```

`build` prints what it wrote (restricted or public, locked or in clear, its counts and size), and on a restricted chest which of the fields it keeps make it restricted.

Dependencies: `obs-corpus-snapshot` (the sharing labels), `obs-report-style` (the page's style), each pinned to a tag; `cryptography` (AES-GCM and PBKDF2, as the browser does them); and the MCP Python SDK (FastMCP).

**Tests** stay off the network and run no model.
They use a small invented bundle, `tests/data/ferry-fares` (made-up texts: documents translated from Danish, one in English, one without statements, statements in no claim, a character outside the Basic Multilingual Plane before an excerpt), which `tests/make_ferry_fares.py` writes, and the specification's example bundle, `tests/data/swiss-dailies` (obs-corpus-snapshot v2.1.0, made-up texts).
They check what goes into the chest and what stays out, the sharing of the chest, the locating of the excerpts, the encryption (a chest the page encrypts, Python decrypts, and the other way round), the links and the snapshot check, and the server's answers.
The page is checked in a headless browser (Playwright's Chromium): unlocking, opening an item by its link or the entry box, the highlights, copying with citation (the same text as the server's), the snapshot check, and the panes scrolling together.
Without Chromium, the page's tests are skipped, except in continuous integration.
GitHub Actions runs them all on every pull request.

### Code

- `src/source_chest/bundle.py` opens the bundle and refuses the ones it can't read.
- `src/source_chest/chest.py` chooses what goes in the chest, and whether it is restricted.
- `src/source_chest/locate.py` finds the excerpts, and the context of an answer without full text.
- `src/source_chest/crypto.py` and `chestfile.py` lock the chest and write it into its page, or read it back.
- `src/source_chest/page/` is the page: its template, its stylesheet and its script.
- `src/source_chest/answers.py` makes the answers that `server.py` (MCP) and `show` give.
- `src/source_chest/links.py` makes chest links and checks snapshot identities.

## Future improvements

- **Search by text,** over the claims and statements.
- **A document with its statements in place:** three panes that scroll together, the statements beside the excerpts they come from in both texts.
- **A hosted chest in the MCP server:** downloaded once from its URL and pinned, as `corpus-query-tool`'s Mode B does; local files only for now.
- **Corpora of more than 10,000 documents:** a folder of shards, fetched as they are needed, which needs a web host.
- **One-click install for public chests** (an MCP bundle, `.mcpb`), for people outside the team.
- **Alignment recorded by translation:** if the interpolated span falls short on long articles, `obs-translate` could record which paragraph renders which, and the specification carry it as a field.
