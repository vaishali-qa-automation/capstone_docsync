# Architecture: docsync - documentation generated and kept in sync with code (EPMCDMETST-80411)

Status: Design (v4: round-1 findings DR-1..DR-13 applied and DR-14..DR-20 accepted as risks in v3; round-2 findings DR-21..DR-24 and DR-27 applied, DR-25 and DR-26 accepted as risks in v4; see Revision History). Input: `requirements.md` (approved, A-1..A-16, OQ-1..OQ-4), `design-review.md` (rounds 1 and 2).

**Authority note (DR-13):** where this document is more specific than `requirements.md`, this document governs for planning, implementation and tests. In particular, FR-3's acceptance example `def a(x, y=1)` renders the parameter list as **`x, y`**, not `x, y=1` (see 5.3 and section 9). `requirements.md` is intentionally not edited.

## 1. Context and Goals

`docsync` is a small local Python CLI. It reads a project folder, statically extracts public module-level functions and Flask routes from `.py` files, and either writes `<path>/docs/API.md` (`sync`) or reports drift against it (`check`).

Goals:
- G-1 Correctness: one section per item, stable order, honest **Not Found** for unknown values (FR-3..FR-8).
- G-2 Safe by construction: `ast` only, never import or execute; never open non-`.py` files; no default values or literals in output (FR-2, FR-19, FR-20, FR-24).
- G-3 Deterministic and idempotent output, byte-identical across runs and platforms, so `check` can compare text exactly (FR-10, FR-11, FR-21).
- G-4 Minimal: standard library only, about 7 small modules, no config file.

Non-goals: see requirements section 5 (classes/methods, Blueprint prefixes, other frameworks, preserving hand-written content).

## 2. Technology Choices

| Concern | Choice | Rationale | Rejected alternatives |
|---|---|---|---|
| Language/runtime | Python 3.10+, stdlib only (A-2) | Required; no supply-chain surface | Click/Typer (third-party), Jinja2 for rendering (unnecessary) |
| CLI parsing | `argparse` with subparsers | Stdlib; gives exit code 2 on usage errors (A-1) | `sys.argv` hand-parsing (more error-prone) |
| Code analysis | `ast.parse` on file bytes + `ast.get_docstring` + sanitised `ast.unparse` for annotations (5.3), all inside `warnings.catch_warnings()` with `simplefilter("ignore")` | Never executes code (FR-19); `ast.parse(bytes)` honours PEP 263 cookies; suppressing warnings stops `SyntaxWarning` from printing source lines (DR-2) | `importlib`/`inspect` (executes code), regex (fragile), `tokenize` (too low-level), raw `ast.unparse` of annotations (leaks literals, DR-1) |
| File discovery | `os.walk(root, followlinks=False, onerror=...)` with in-place pruning of excluded dirs and of symlinked/junction dirs (shared `is_link_or_junction` helper, 5.6); symlinked files skipped; resolve-inside-root check on every file | Prunes before descent (fast, A-10); never follows links or NTFS junctions on any supported Python (FR-24, DR-10, DR-27); a `*.py` link can never point the extractor at `.env` (DR-23); unreadable dirs are reported (DR-4) | `Path.rglob("*.py")` (cannot prune; link handling varies by version); following file links with a resolved-suffix check (more rules, same result in practice) |
| Doc format / section identity | Markdown with whole-line HTML-comment markers `<!-- docsync:begin KEY -->` / `<!-- docsync:end -->` around each section | Invisible when rendered; reliably parseable for per-section diff (FR-10..FR-12) | Parsing Markdown headings (ambiguous); sidecar JSON state file (second source of truth, extra file written) |
| Diff | Exact string comparison of each rendered section keyed by item key (A-9), plus a full-document comparison for layout drift (DR-5) | Rendering is deterministic, so "content differs" == "strings differ" | `difflib` similarity (not needed; we only classify) |
| Atomic write | `tempfile.mkstemp(dir=docs_dir, prefix=".API.md.", suffix=".tmp")`, write **bytes**, `flush` + `os.fsync` + close, copy mode, `os.replace`, unlink temp in `finally` (full recipe in 5.5) | Same-directory rename is atomic on POSIX and Windows; bytes avoid Windows `\r\n` translation (DR-8) | `NamedTemporaryFile` in text mode (CRLF on Windows, open handle blocks replace, `0600` mode); direct `write_text` (partial file on failure) |
| Packaging | `pyproject.toml`, setuptools build backend, console script `docsync = docsync.cli:main`, plus `python -m docsync` | Standard; setuptools is build-time only | Poetry/hatch (extra tooling) |
| Tests | pytest (dev-only dependency), fixtures built in `tmp_path` | Required by NFR Maintainability | unittest (more verbose) |

## 3. Components

### 3.1 Component diagram

```mermaid
flowchart LR
    User([Developer / CI]) --> CLI
    subgraph docsync package [src/docsync]
        CLI[cli.py<br/>argparse, path validation,<br/>orchestration, output, exit codes]
        SCAN[scanner.py<br/>find .py files, exclusions,<br/>link/junction guard, dir warnings]
        EXT[extractor.py<br/>ast parse, functions, Flask routes,<br/>annotation sanitiser]
        MOD[models.py<br/>Item, Route, DiffResult]
        REN[renderer.py<br/>render section and document,<br/>value escaping]
        DOC[docfile.py<br/>confinement check, read and parse<br/>existing API.md, confined atomic write]
        DIFF[differ.py<br/>classify added / updated / removed,<br/>layout check]
    end
    CLI --> SCAN
    CLI --> EXT
    CLI --> REN
    CLI --> DOC
    CLI --> DIFF
    EXT --> MOD
    REN --> MOD
    DIFF --> MOD
    DOC -- is_link_or_junction --> SCAN
    SCAN -. reads dir entries .-> FS[(Project folder)]
    EXT -. reads .py bytes only .-> FS
    DOC -. reads/writes docs/API.md only .-> FS
```

### 3.2 Responsibilities

| Component | Responsibility | Must not |
|---|---|---|
| `cli.py` | Reconfigure stdout/stderr with `errors="backslashreplace"` first (DR-12); build argparse parser (`sync <path>`, `check <path>`); validate path; call `docfile.check_confined` in **both** commands before any read (DR-21); call scanner, extractor, renderer, docfile, differ; print warnings to stderr and results to stdout (A-14); return exit code | Contain parsing/rendering logic; print `str(exc)` of unexpected exceptions; read `docs/API.md` before `check_confined` has passed |
| `__main__.py` | `raise SystemExit(main())` for `python -m docsync` | - |
| `scanner.py` | Walk the root; prune `EXCLUDED_DIRS` and any directory for which `is_link_or_junction` is true (5.6); skip symlinked files (DR-23); skip files whose relative path is not valid UTF-8, with a warning (DR-22); keep only `.py` files whose resolved path is inside the resolved root; collect warnings for unreadable directories; return sorted files and warnings. Hosts the shared `is_link_or_junction` helper (DR-27) | Open any file; follow directory links, junctions or file links |
| `extractor.py` | For each file: read bytes, `ast.parse` (warnings suppressed), collect public module-level `FunctionDef`/`AsyncFunctionDef`; detect Flask route decorators; sanitise annotations; build `Item`s; turn every per-file failure into a warning (DR-24) | Import or execute code; read default nodes; include source text or exception messages in warnings; let one file's failure abort the run |
| `models.py` | Frozen dataclasses `Item`, `Route`, `DiffResult`; constant `NOT_FOUND = "Not Found"` | - |
| `renderer.py` | Turn an `Item` into its exact section text (5.4 contract); escape/validate values; assemble the whole document | Emit timestamps, absolute paths, line numbers, default values, trailing whitespace or `\r` |
| `docfile.py` | Confinement check of `docs` and `docs/API.md` (5.5, DR-21); read existing `docs/API.md` as bytes; normalise to text (`\r\n`/`\r` -> `\n`); parse marker-delimited sections into `{key: text}`; confined atomic write | Write anywhere except `<root>/docs/API.md`; **read or write** through a linked/junction `docs` directory or a linked `API.md`; use `splitlines()` |
| `differ.py` | Compare expected `{key: text}` with existing `{key: text}`; return sorted added/updated/removed key lists; compare normalised full text for layout drift | Do I/O |

Planned layout (for the planner):

```
pyproject.toml
README.md
.gitattributes                      # *.md text eol=lf  (DR-11)
src/docsync/{__init__,__main__,cli,scanner,extractor,models,renderer,docfile,differ}.py
tests/test_*.py
examples/sample_app/{app.py,utils.py,docs/API.md}
```

## 4. Data Flow

```mermaid
sequenceDiagram
    actor U as User
    participant C as cli
    participant S as scanner
    participant E as extractor
    participant R as renderer
    participant F as docfile
    participant D as differ

    U->>C: docsync sync|check <path>
    C->>C: reconfigure stdout/stderr (backslashreplace)
    C->>C: validate path (exists, is dir) else stderr error, exit 2
    C->>F: check_confined(root)  [both commands, before any read]
    F-->>C: ok, or DocsLinkError (stderr refusal, exit 2)
    C->>S: find_python_files(root)
    S-->>C: sorted .py paths, dir warnings
    C->>E: extract_items(root, files)
    E-->>C: items, file warnings
    C->>R: render_sections(items) and render_document(items)
    R-->>C: expected {key: section}, full document text
    C->>F: read_existing(root)
    F-->>C: raw bytes or None
    C->>F: parse_sections(normalise(raw))
    F-->>C: existing {key: section}, parse warnings
    C->>C: print all warnings to stderr
    C->>D: diff(expected, existing, document, normalised existing)
    D-->>C: DiffResult(added, updated, removed, layout_differs)
    alt sync
        C->>F: write_atomic(root, document) unless raw == document.encode("utf-8")
        F-->>C: ok, or OSError / link refusal (stderr error, exit 2)
        C-->>U: stdout summary "N added, N updated, N removed", exit 0
    else check
        alt DiffResult.in_sync
            C-->>U: "Docs are in sync" + summary, exit 0
        else differences
            C-->>U: grouped listing (incl. layout line) + summary, exit 1
        end
    end
```

Notes:
- `check_confined` runs in both commands right after path validation and before `read_existing` (DR-21). A linked or junction `docs`, or a linked `docs/API.md`, therefore exits 2 in `check`, in `sync` with changes, and in `sync` whose output is unchanged (the "skip write" path is never reached). The target of the link is never opened.
- `check` never calls `write_atomic` (FR-12).
- Comparison rules (DR-5, DR-11):
  - Per-section classification compares newline-normalised text.
  - `check` reports in sync only if the section maps are equal **and** the normalised existing full text equals `render_document(items)`. If the file is absent, or the maps are equal but the full text differs (reordered sections, edited header, text between sections, missing final newline), `layout_differs` is true and `check` exits 1.
  - `sync` treats the doc as unchanged only when `raw_bytes == render_document(items).encode("utf-8")`. A file that differs only by CRLF endings passes `check` but is rewritten to LF once by `sync`, after which it is stable. This is the single intended difference between the two predicates.
- Because the full document is regenerated from the same deterministic renderer, unchanged items produce byte-identical sections, so only sections of added/updated/removed items differ in the file (FR-10).

## 5. Interfaces and Contracts

### 5.1 CLI

```
docsync sync  <path>
docsync check <path>
python -m docsync ...   (same)
```

| Situation | stdout | stderr | Exit |
|---|---|---|---|
| `sync` success (any counts, including empty project) | `Wrote docs/API.md` or `docs/API.md is up to date`, then `N added, N updated, N removed` | warnings, if any | 0 |
| `check`, no differences | `Docs are in sync`, then `0 added, 0 updated, 0 removed` | warnings | 0 |
| `check`, differences (incl. missing doc, layout drift) | grouped listing (below), then summary | warnings | 1 |
| Unknown subcommand / missing `<path>` | - | argparse usage | 2 |
| Path missing or not a directory | - | `Error: path not found: <path>` / `Error: not a directory: <path>` | 2 |
| `<path>/docs` is a symlink/junction or resolves outside the root, or `<path>/docs/API.md` is a symlink/junction (**both commands**, checked before reading; DR-21) | - | `Error: refusing to follow link: <path>/docs` or `Error: refusing to follow link: <path>/docs/API.md` | 2 |
| `<path>/docs` exists but is not a directory, doc unreadable, or write fails | - | `Error: cannot write <path>/docs/API.md: <reason>` (or `cannot read`) | 2 |
| Unexpected exception | - | `Error: unexpected failure (<ExceptionType>)` | 2 |

Drift listing format (`check`). Groups always appear in this order; each item line is `KEY` = `relative/path.py::name`:

```
Missing from docs (1):
  - app.py::create_user
Outdated in docs (1):
  - utils.py::add
Removed from code (1):
  - utils.py::old_helper
Document layout differs from generated output (run docsync sync)
1 added, 1 updated, 1 removed
```

Empty groups are omitted. The layout line appears only when the doc exists and `layout_differs` is true. When the doc file is absent, the first line is `docs/API.md not found` and then all items are listed as missing (FR-14). With zero items and no file, the output is `docs/API.md not found`, then `0 added, 0 updated, 0 removed`, and the exit code is 1 (DR-5).

Warning formats (stderr, never include source text or `str(exc)`):
- `Warning: skipped <relpath>: syntax error at line N`, or `Warning: skipped <relpath>: syntax error` when `SyntaxError.lineno` is `None` (DR-24)
- `Warning: skipped <relpath>: cannot read file (<OSError strerror>)`
- `Warning: skipped <relpath>: cannot parse file (<ExceptionType>)` for any other exception from parsing or Item building, for example `ValueError` (incl. `UnicodeDecodeError`, null bytes), `RecursionError`, `MemoryError`, or an unexpected `AttributeError`/`IndexError` from a malformed annotation (DR-3, DR-24)
- `Warning: skipped <relpath>: file name is not valid UTF-8` (DR-22; `<relpath>` is printed through the `backslashreplace` stream)
- `Warning: skipped <reldir>/: cannot read directory (<strerror>)` (DR-4)
- `Warning: duplicate definition <key>; using the last one`
- `Warning: ignored malformed section in docs/API.md: <reason>`

### 5.2 Internal Python interfaces

```python
# models.py
NOT_FOUND = "Not Found"

@dataclass(frozen=True)
class Route:
    methods: tuple[str, ...]   # e.g. ("GET",), ("POST", "PUT"); ("Not Found",) if not a valid literal
    path: str                  # validated literal string or NOT_FOUND

@dataclass(frozen=True)
class Item:
    rel_path: str              # POSIX style, relative to root
    name: str
    lineno: int                # ordering only; never rendered
    is_async: bool
    params: tuple[str, ...]    # names + sanitised annotation, never defaults, e.g. ("x", "y: int", "*args")
    docstring: str | None      # None -> rendered as NOT_FOUND
    routes: tuple[Route, ...]  # empty -> plain function

    @property
    def key(self) -> str: ...  # f"{rel_path}::{name}"

@dataclass(frozen=True)
class DiffResult:
    added: tuple[str, ...]; updated: tuple[str, ...]; removed: tuple[str, ...]
    layout_differs: bool       # DR-5; True also when the doc file is absent
    @property
    def in_sync(self) -> bool: ...   # no added/updated/removed and not layout_differs

# scanner.py
# Fixed list, not configurable in this story (OQ-1 resolved).
EXCLUDED_DIRS = frozenset({"venv", ".venv", "__pycache__", ".git", "site-packages", "tests", "docs"})
def find_python_files(root: Path) -> tuple[list[Path], list[str]]: ...   # files sorted by POSIX rel path, warnings (DR-4)
def is_link_or_junction(path: Path) -> bool: ...                          # shared helper, rule in 5.6 (DR-27)

# extractor.py
def extract_items(root: Path, files: list[Path]) -> tuple[list[Item], list[str]]: ...  # items, warnings
def sanitize_annotation(node: ast.expr) -> ast.expr: ...                               # DR-1, rules in 5.3

# renderer.py
def render_section(item: Item) -> str: ...
def render_sections(items: list[Item]) -> dict[str, str]: ...   # key -> section text
def render_document(items: list[Item]) -> str: ...

# docfile.py
class DocsLinkError(OSError): ...                               # DR-9; carries the offending path (docs or docs/API.md)
def doc_path(root: Path) -> Path: ...                           # root / "docs" / "API.md"
def check_confined(root: Path) -> None: ...                     # raises DocsLinkError (5.5 step 1, DR-21)
def read_existing(root: Path) -> bytes | None: ...              # call only after check_confined; None if absent; raises OSError
def normalise(raw: bytes) -> str: ...                           # UTF-8 decode, "\r\n" and "\r" -> "\n"
def parse_sections(text: str) -> tuple[dict[str, str], list[str]]: ...  # sections, warnings
def write_atomic(root: Path, text: str) -> None: ...            # raises OSError / DocsLinkError (5.5)

# differ.py
def diff(expected: dict[str, str], existing: dict[str, str],
         document: str, existing_text: str | None) -> DiffResult: ...

# cli.py
def main(argv: list[str] | None = None) -> int: ...
```

### 5.3 Extraction rules

- Only direct children of `ast.Module.body` that are `FunctionDef`/`AsyncFunctionDef` with names not starting with `_` (A-7).
- Parsing: `ast.parse(source_bytes, filename=rel_path)` inside `warnings.catch_warnings()` + `warnings.simplefilter("ignore")`. `ast.unparse` of sanitised annotations runs inside the same guard (DR-2).
- Per-file failure handling (DR-3, DR-24): reading catches `OSError`. Parsing **and** Item building (including annotation sanitising and unparsing) are wrapped together in one `try` with two handlers, in this order:
  1. `except SyntaxError` -> `syntax error at line N`, or just `syntax error` when `lineno` is `None`.
  2. `except Exception` (per-file catch-all; it covers `ValueError`, `RecursionError`, `MemoryError` and any extractor bug such as `AttributeError`/`IndexError` from a malformed annotation) -> `cannot parse file (<ExceptionType>)`.
  Either skips the whole file with a warning (5.1 formats, type name only, never `str(exc)`), and the run continues (FR-17, A-16). `BaseException` subclasses such as `KeyboardInterrupt` are not caught.
- Parameters, in signature order: positional-only, `/` marker, regular, `*args` or bare `*`, keyword-only, `**kwargs`. Each is shown by name: `name`, or `name: <ast.unparse(sanitize_annotation(annotation))>` when annotated (`*args`/`**kwargs` keep their star prefix). Default values are never shown, and there is no `=...` placeholder. The `args.defaults`/`kw_defaults` nodes are never read (FR-20, A-3; OQ-5).
  - **FR-3 rule (DR-13):** for `def a(x, y=1)` the extracted and rendered parameter list is `x, y`. This document governs over the `x, y=1` wording in FR-3's acceptance check.
- **Annotation sanitiser (DR-1).** `sanitize_annotation` rebuilds the annotation AST from a whitelist before unparsing:
  - Kept: `Name`; `Attribute` (with its `value` sanitised); `Subscript` (value and slice sanitised); `Tuple`/`List` (each element sanitised); `BinOp` with `BitOr` (both sides sanitised); `Constant(None)`; `Constant(Ellipsis)`.
  - `Annotated[T, ...]`: a `Subscript` whose value is `Name("Annotated")` or an `Attribute` with `attr == "Annotated"` becomes `sanitize(T)`. All metadata is dropped. `T` is chosen as follows (DR-24): if the slice is a non-empty `Tuple`, `T = slice.elts[0]`; if the slice is an empty `Tuple` (`Annotated[()]`), the result is `Constant(Ellipsis)`; otherwise `T` is the slice itself (`Annotated[int]` -> `int`).
  - Everything else becomes `Constant(Ellipsis)` (rendered `...`). This includes every `str`, `bytes` and number constant, `Call`, `Lambda`, f-strings and comprehensions.
  - Examples: `Literal["abc123"]` -> `Literal[...]`; `x: "abc123"` -> `x: ...`; `dict[str, "Foo"]` -> `dict[str, ...]`; `Annotated[str, Query(default="abc123")]` -> `str`; `int | None` -> `int | None`.
  - Accepted trade-off: quoted forward references (`"Foo"`) are lost as `...`, because a string literal cannot be told apart from a secret.
  - Return annotations and PEP 695 `type_params` are not rendered.
- Docstring: `ast.get_docstring(node, clean=True)`; `None` or empty/whitespace-only -> `NOT_FOUND` (A-12).
- Route decorator: an `ast.Call` whose `func` is an `ast.Attribute` with `attr` in `{route, get, post, put, delete, patch}` (A-8). Bare `@app.route` without a call is not a route.
  - Path: first positional arg, else keyword `rule`. It must be an `ast.Constant` of type `str` that passes the single-line check in 5.4, else `NOT_FOUND`.
  - Methods: for `route`, keyword `methods` as a list/tuple of `str` constants, uppercased, de-duplicated in declared order. If absent -> `("GET",)` (FR-5). If present but not a literal list of strings, or any entry fails the single-line check -> `(NOT_FOUND,)`. For shortcuts, the method is the attribute name uppercased.
  - Multiple route decorators -> one `Item` with several `Route`s in decorator order (A-8, FR-6).
- Duplicate key in one file (function redefined): keep the last definition (matches Python semantics) and emit a warning; ordering uses the kept definition's line.
- Ordering: sort by `(rel_path, lineno, name)`; `name` is the documented tie-break (FR-8, A-6).

### 5.4 Document format (byte contract between renderer and docfile)

Example (the first three lines are the file header):

```markdown
# API Reference

<!-- Generated by docsync. Do not edit by hand; run `docsync sync <path>`. -->

<!-- docsync:begin app.py::create_user -->
### `create_user`

- **Type:** route
- **Source:** `app.py`
- **Routes:** `POST /users`
- **Parameters:** `user_id`, `notify`

**Docstring:**

    Create a user.

    Returns the new id.

<!-- docsync:end -->
```

Content rules:
- `Type` is `function`, `async function`, `route` or `async route`. The `Routes` line appears only for routes. Methods are joined by `, `, with one `METHODS path` entry per route, entries joined by `; `.
- `Parameters` lists names (with sanitised annotation if present), each in backticks, joined by `, `, in signature order. In the example, `notify` has a default in code (`notify=True`), which is not shown. It shows `none` when the function takes no parameters (an empty list is a known value, not Not Found).
- A missing docstring renders as the single indented line `    Not Found`.
- No line numbers in sections, so adding code above an item does not mark it updated (FR-10).
- Empty project body: `_No public functions or routes found: Not Found_` (FR-18).

Byte contract (DR-6, DR-7):
- **Section text.** `render_section` returns the lines from the `<!-- docsync:begin KEY -->` line through the `<!-- docsync:end -->` line inclusive, joined by `\n`, with **no** trailing newline. `parse_sections` returns exactly the same string for each key, so `parse_sections(render_document(items))[0] == render_sections(items)` for any items (round-trip invariant).
- **Document.** `render_document` = header lines (`# API Reference`, blank, generated comment, blank), then the sections joined by `\n\n` (exactly one blank line between sections), then a single `\n`. For an empty project, the header is followed by the empty notice line and a single `\n`.
- **Line splitting.** Both renderer and parser split only with `text.split("\n")`. `str.splitlines()` is never used, because it also splits on `\x0b`, `\x0c`, `\x1c`-`\x1e`, `\x85`, `U+2028` and `U+2029`.
- **Docstring normalisation** (renderer):
  1. `\r\n` and `\r` become `\n`.
  2. Every other C0 control character except `\n` and `\t`, plus DEL, C1 (`\x80`-`\x9f`), `U+2028`, `U+2029` and lone surrogates (`U+D800`-`U+DFFF`, DR-22), becomes a visible backslash escape in Python `repr` style: `\xNN` for code points up to `0xFF` (for example form feed becomes the four characters `\x0c`), and `\uNNNN` above that (for example a lone `U+D800` becomes the six characters `\ud800`). After this rule every rendered string is encodable as strict UTF-8.
  3. Each line is `rstrip()`-ed. Non-blank lines are indented by 4 spaces. Blank lines are emitted as empty lines with no indent.
- **Single-line values** (route path, method strings). If a value contains any character covered by rule 2 (including a lone surrogate, DR-22), a `\n`/`\r`, or a backtick, it is rendered as `Not Found`. Function names are identifiers decoded from valid source, and sanitised annotations contain no string constants, so neither can carry such characters. Relative paths that are not valid UTF-8 never reach the renderer (scanner skips them, DR-22); other path oddities are covered by R-12.
- **No whitespace at line ends.** No rendered line ends in whitespace, so stripping trailing whitespace from every line of a generated file leaves it byte-identical.
- **Encoding.** Line endings are always `\n`, the file is UTF-8 without BOM, and it ends with a single `\n` (FR-21, Portability).
- **Parsing.** The parser recognises markers only as whole lines matching `^<!-- docsync:begin (.+) -->$` and `^<!-- docsync:end -->$`. Text outside markers is ignored for the per-section map, but still counts in the full-text layout comparison (DR-5). An unterminated or duplicate section is ignored with a warning; the item then shows as added/updated, and the next `sync` repairs the file.

### 5.5 Confinement and confined atomic write (DR-8, DR-9, DR-21)

`check_confined(root)` (called by the CLI in both commands before `read_existing`, and again inside `write_atomic`):
- Let `docs = root / "docs"` and `api = docs / "API.md"`. If `docs` does not exist (`os.path.lexists` false), return: there is nothing to read, and `write_atomic` re-checks after `mkdir`.
- If `is_link_or_junction(docs)` (5.6), or `normcase(realpath(docs)) != normcase(join(realpath(root), "docs"))`, raise `DocsLinkError(docs)`.
- If `os.path.lexists(api)` and `is_link_or_junction(api)`, raise `DocsLinkError(api)`. This stops `sync` from silently replacing a linked `API.md` with a regular file or copying the target's mode.
- The CLI reports `Error: refusing to follow link: <offending path>` and exits 2. Nothing is read or written.

`write_atomic(root, text)`:
1. **Confinement.** `check_confined(root)`.
2. `docs.mkdir(exist_ok=True)`, then `check_confined(root)` again (post-`mkdir` re-check).
3. `data = text.encode("utf-8")`.
4. Create the temp file: `fd, tmp = tempfile.mkstemp(dir=docs, prefix=".API.md.", suffix=".tmp")`.
5. Write `data` in binary mode through `os.fdopen(fd, "wb")`, then `flush()`, `os.fsync()` and close. The file is closed before the replace.
6. Set the mode: copy the mode of the existing `API.md` if present; otherwise use `0o644 & ~umask` (read the umask with `os.umask(0)` and restore it immediately; single-threaded).
7. `os.replace(tmp, doc_path)`. On Windows `PermissionError`, retry up to 3 times with a 100 ms sleep (antivirus or indexer locks, R-6).
8. In `finally`: if `tmp` still exists, unlink it. An existing `API.md` is never touched on failure (A-11). (Known limitation on Windows with a read-only `API.md`: see R-17.)

### 5.6 Link and junction detection (DR-27)

One helper, `scanner.is_link_or_junction(path)`, is used by the scanner (directory pruning) and by `docfile.check_confined`. It works on Python 3.10+:

```python
def is_link_or_junction(path: Path) -> bool:
    if os.path.islink(path):                      # symlinks (files and dirs), all versions
        return True
    isjunction = getattr(os.path, "isjunction", None)
    if isjunction is not None:                    # 3.12+
        return isjunction(path)
    if not os.path.isdir(path):                   # junctions are always directories
        return False
    # 3.10/3.11 fallback: realpath resolves junctions on Windows (3.8+)
    parent_real = os.path.realpath(os.path.dirname(path))
    expected = os.path.join(parent_real, os.path.basename(path))
    return os.path.normcase(os.path.realpath(path)) != os.path.normcase(expected)
```

- On POSIX the fallback never fires for a plain directory (its realpath equals parent realpath + name), so it costs one `realpath` per directory and changes nothing.
- A false positive only prunes a directory or refuses a `docs` directory; it can never cause a link to be followed (fail-safe direction).
- The scanner applies it to each `dirnames` entry before descent. Files are skipped if `os.path.islink` is true (DR-23), independent of this helper.

## 6. Configuration

None. No config file, environment variables or flags beyond the subcommand and `<path>`. Exclusions are the fixed constant `EXCLUDED_DIRS` (`venv`, `.venv`, `__pycache__`, `.git`, `site-packages`, `tests`, `docs`; A-5). They are not configurable in this story (OQ-1 resolved); configurable exclusions (for example an `--exclude` flag) are a possible future enhancement and out of scope. Output location is fixed at `<path>/docs/API.md` (A-13). The repo ships `.gitattributes` with `*.md text eol=lf` so the committed example doc keeps LF endings on Windows checkouts (DR-11).

## 7. Secrets Handling

- Only files with the exact suffix `.py` are opened. The scanner returns only those, and the extractor opens only what the scanner returns. Symlinked files are skipped, so a link such as `config.py -> .env` is never opened (DR-23). `.env` and every other file are never opened (FR-2, A-4).
- `docs/API.md` is read only after `check_confined` passes in both commands, so a linked `docs` directory or linked `API.md` can never make the tool read a file outside the root (DR-21).
- Default values are never read into or stored in `Item`, and nothing about them is rendered (FR-20).
- Annotations pass through the whitelist sanitiser (5.3). Every string, bytes or number literal and every call (for example `Query(default=...)`) becomes `...`, and `Annotated` metadata is dropped. No code literal can reach the doc through an annotation (FR-20, A-3; DR-1, closes former R-2).
- Python warnings are suppressed around `ast.parse`/`ast.unparse`, so `SyntaxWarning` cannot echo source lines to stderr (DR-2).
- Warnings and errors never include source text (`SyntaxError.text` is discarded), file contents or `str(exc)`. They contain only the relative path, a line number, the exception type and a fixed reason (DR-3).
- Docstrings and route paths are reproduced as written; that is the documented intent (A-12, FR-4). A secret placed in either would be published (R-3).
- No network access, no logging to files, no environment variables read.

## 8. Error Handling Strategy

| Case | Detection | Behaviour | Exit |
|---|---|---|---|
| Path missing / not a directory | `Path.exists()` / `is_dir()` before any other work | stderr error naming path and reason; no file created (FR-16) | 2 |
| Usage error | argparse | usage to stderr | 2 |
| Unreadable directory during walk | `os.walk` `onerror` callback | warning naming the directory, continue (DR-4); its items are then reported as removed | unchanged |
| Unreadable `.py` (permissions, locked) | `OSError` on `read_bytes` | warning, skip file, continue (FR-17, A-16) | unchanged |
| Syntax error (with or without line number) | `SyntaxError` from parse | warning `syntax error at line N`, or `syntax error` if `lineno` is `None`; skip file, continue (DR-24) | unchanged |
| Null bytes / bad encoding / pathological nesting / malformed annotation / any other per-file bug | any other `Exception` from parse or Item building (per-file catch-all) | warning `cannot parse file (<ExceptionType>)`, skip file, continue (DR-3, DR-24) | unchanged |
| File name not valid UTF-8 (lone surrogate in the relative path) | `rel_path.encode("utf-8")` fails in the scanner | warning, file skipped before it is opened (DR-22) | unchanged |
| Lone surrogate in a docstring or route path literal | renderer rule 2 / single-line check | docstring: escaped as `\udXXX`; route path or method: `Not Found` (DR-22) | - |
| Symlinked file (for example `config.py -> .env`) | `os.path.islink` in the scanner | skipped silently, never opened (DR-23) | - |
| `SyntaxWarning` during parse | Python warnings | suppressed, nothing printed (DR-2) | - |
| Empty repo / no public items | items list empty | `sync` writes header + empty notice; `check` compares as usual (FR-18) | 0 (sync) |
| `docs/API.md` missing on `check` | `read_existing` returns `None` | existing = `{}`, `layout_differs = True`; `docs/API.md not found`, all items listed as missing (FR-14, DR-5) | 1 |
| `docs/API.md` missing on `sync` | same | create `docs/` and write (FR-9) | 0 |
| Existing doc unreadable or not valid UTF-8 | `OSError` / `UnicodeDecodeError` | stderr `cannot read` error (R-15) | 2 |
| Existing doc malformed / hand-edited / reordered | parser warnings, full-text mismatch | affected items counted as added/updated, or layout drift reported; `sync` overwrites whole file (A-13, DR-5) | per diff |
| Existing doc with CRLF endings | bytes differ, normalised text equal | `check` in sync; `sync` rewrites to LF once (DR-11) | 0 |
| `docs` is a symlink/junction or resolves outside root, or `docs/API.md` is a symlink/junction | `check_confined` (5.5), run in **both** commands before reading, and again inside `write_atomic` | stderr refusal naming the offending path; nothing read or written; applies also to `sync` whose output is unchanged (DR-9, DR-21) | 2 |
| `docs` exists as a file / write fails | `OSError` from mkdir/temp/replace | temp file removed, stderr error; existing doc untouched (A-11, DR-8) | 2 |
| Value not statically known or unsafe to render (path, methods, docstring) | non-literal AST node, control chars, `None` | rendered as `Not Found` (FR-7, DR-6) | - |
| Directory symlink or junction | `is_link_or_junction` (5.6) while walking, on 3.10+ | pruned, not descended (FR-24, DR-10, DR-27) | - |
| Any file resolving outside root | `resolve().is_relative_to(root.resolve())` false, checked for every file | silently skipped (FR-24, DR-10) | - |
| Non-ASCII names on a legacy console | stdout/stderr reconfigured with `backslashreplace` | escaped output, no crash (DR-12) | - |
| Unexpected exception | top-level `try` in `main` | stderr `Error: unexpected failure (<ExceptionType>)`, no message text (DR-3) | 2 |

## 9. Traceability

| Req | Components | Mechanism |
|---|---|---|
| FR-1 | cli | argparse subparsers `sync`, `check`; usage errors exit 2 |
| FR-2 | scanner, extractor | suffix filter `.py`; `EXCLUDED_DIRS` pruning; symlinked files skipped so a `*.py` link to `.env` is never opened (DR-23) |
| FR-3 | extractor, renderer | module-level public defs; parameters by name only (5.3). **Governing acceptance (DR-13):** `def a(x, y=1)` documents `x, y`, not `x, y=1`. Planning and tests follow this document. |
| FR-4 | extractor, renderer | route decorator rules (5.3); single-line value check (5.4) |
| FR-5 | extractor | default `("GET",)` |
| FR-6 | extractor | one `Item` per function; routes attached to it |
| FR-7 | models, extractor, renderer | `NOT_FOUND` constant; unsafe single-line values -> `Not Found` |
| FR-8 | renderer, cli | sort `(rel_path, lineno, name)`; fixed output path |
| FR-9 | docfile | `mkdir(exist_ok=True)` after confinement check |
| FR-10 | renderer, differ, docfile | deterministic sections, no line numbers, write only if bytes differ |
| FR-11 | differ | key-based classification on normalised text |
| FR-12 | cli, differ | grouped listing incl. layout drift; no write in `check`; exit 1 |
| FR-13 | cli, differ | `Docs are in sync` only when section maps and full normalised text match (DR-5) |
| FR-14 | docfile, differ, cli | missing file -> empty map, `docs/API.md not found`, all missing, exit 1 |
| FR-15 | cli | summary line on every successful run |
| FR-16 | cli | early validation, exit 2 |
| FR-17 | scanner, extractor, cli | warn-and-skip for files (per-file `except Exception` catch-all, syntax error without line number) and unreadable directories; files with non-UTF-8 names skipped with a warning (DR-3, DR-4, DR-22, DR-24) |
| FR-18 | renderer | header + empty notice |
| FR-19 | extractor | `ast.parse` only, no import |
| FR-20 | extractor, renderer | defaults never read; annotation whitelist sanitiser (DR-1) |
| FR-21 | renderer, docfile | byte contract 5.4, `\n` only, no trailing whitespace, binary write, skip identical bytes; surrogates escaped so the document always encodes as UTF-8 (DR-6, DR-7, DR-8, DR-22) |
| FR-22 | (repo content) examples/, `.gitattributes` | generated by the tool; tests compare bytes after a fresh `sync` in `tmp_path` (DR-11) |
| FR-23 | (repo content) README.md | usage, exit codes, known limitations (section 10) |
| FR-24 | scanner | `followlinks=False`; prune symlinked and junction dirs via `is_link_or_junction` (5.6, works on 3.10/3.11); skip symlinked files; resolve-inside-root check on every file (DR-10, DR-23, DR-27) |
| NFR Security | scanner, extractor, docfile, cli | sections 7, 8, 5.5 and 5.6 (sanitiser, warning suppression, `check_confined` before any read in both commands, confined write) (DR-21) |
| NFR Performance | scanner, extractor | pruned walk, single parse per file, no imports |
| NFR Reliability | cli, docfile | error table (section 8); atomic write recipe (5.5) |
| NFR Maintainability | all | one concern per module; pytest per module + CLI end-to-end |
| NFR Portability | renderer, scanner, docfile, cli | POSIX relative paths, binary `\n` writes, junction handling on 3.10+ (5.6, DR-27), console `backslashreplace` |

Required tests introduced by v3 (for the planner):
- FR-3 (DR-13): `def a(x, y=1)` renders `x, y`.
- DR-1: `abc123` is absent from the doc for `Annotated[str, Query(default="abc123")]`, `Literal["abc123"]`, `x: "abc123"` and `x: dict[str, "abc123"]`.
- DR-2: a file containing `"\d"` produces no source line on stderr.
- DR-3: a deeply nested expression is skipped with a warning while other files are documented.
- DR-4: an unreadable directory produces a warning (simulated via the `onerror` path).
- DR-5: reordered sections, an edited header, and zero items with no file each make `check` exit 1.
- DR-6/DR-7: the round-trip invariant for adversarial docstrings and paths; the trailing-whitespace strip invariant.
- DR-8: the write produces LF-only bytes; no temp file remains after a forced failure.
- DR-9: a symlinked `docs` is refused (skip if symlinks are not permitted).
- DR-12: a non-ASCII function name under a forced `cp1252` stream.

Required tests introduced by v4 (for the planner; symlink/junction tests `pytest.skip` where the OS does not allow creating them, R-11):
- DR-21: `check` with a symlinked `docs` exits 2 and the link target is never opened (monkeypatched open records paths). `sync` with a symlinked `docs` whose content equals the generated output still exits 2. `check` and `sync` with `docs/API.md` as a symlink (for example to `../../secrets.env`) exit 2 with `refusing to follow link: <path>/docs/API.md`, and the link is left in place.
- DR-22: a docstring containing `\ud800` and a route path containing `\udc80` (as source escapes): `sync` exits 0, the docstring shows `\ud800`, the route path shows `Not Found`, and a following `check` exits 0. On POSIX, a file whose name is not valid UTF-8 is skipped with the `file name is not valid UTF-8` warning while other files are documented.
- DR-23: `config.py -> .env` is not opened (monkeypatched open) and produces no section.
- DR-24: `Annotated[int]` renders `int`; `Annotated[()]` renders `...`; a monkeypatched `SyntaxError` with `lineno=None` gives `syntax error` with no line suffix; an `AttributeError` forced during Item building for one file skips only that file with `cannot parse file (AttributeError)`, and the run exits normally.
- DR-27: on Windows, an in-root junction and a junction to a directory outside the root (created with `_winapi.CreateJunction`, no admin rights needed) are both pruned; a junction `docs` is refused by `check` and `sync` (exit 2). The same tests run again with `os.path.isjunction` removed (`monkeypatch.delattr(os.path, "isjunction", raising=False)`) to exercise the 3.10/3.11 fallback. On POSIX, a symlinked directory is pruned, and `is_link_or_junction` is false for a plain directory.

## 10. Risks and Open Questions

### Risks

| ID | Risk | Mitigation / rationale |
|---|---|---|
| R-1 | Syntactic route detection gives false positives (e.g. `@cache.get(...)`) or misses routes registered via `add_url_rule` | Accepted per A-8; documented in README. |
| R-2 | (Closed in v3.) Annotation literals leaking into the doc | Replaced by the whitelist sanitiser (5.3, DR-1). Residual: forward-ref names become `...` (R-8). |
| R-3 | Secrets written inside docstrings or route path literals would be published (DR-20) | FR-4/A-12 require them as written; README warns not to put secrets in docstrings or route paths. |
| R-4 | Not following directory links or junctions at all is stricter than FR-24 | Deliberate: simpler, and avoids cycles (now including NTFS junctions, DR-10). Files reachable through an in-root link are normally reachable directly. |
| R-5 | Users hand-edit `API.md`; edits are lost on `sync` | A-13 (tool-owned file); header comment warns. |
| R-6 | `os.replace` on Windows can fail if `API.md` is open in another program | Bounded retry (5.5); then error, exit 2, existing doc untouched. |
| R-7 | Python version differences: `ast.unparse` text and grammar (3.11+ `except*`, 3.12 PEP 695 `def f[T]` and `type X = ...` are syntax errors on 3.10) make items appear or disappear by interpreter (DR-19) | Minimum 3.10; README states the doc must be generated with the same Python minor version CI uses; `type_params` are not rendered. |
| R-8 | Forward-reference annotations (`"Foo"`) render as `...` | Accepted trade-off of DR-1: a string literal cannot be told apart from a secret. |
| R-9 | Unreadable directories make their items appear as "removed", and `sync` deletes those sections | A warning names the directory (DR-4); the user fixes permissions and re-runs. |
| R-10 | A virtualenv named `.env/` or `env/` is not excluded, so it is scanned (slow, noisy doc) (DR-14) | Exclusion list fixed by OQ-1; README advises naming venvs `.venv`/`venv`. A `pyvenv.cfg` pruning rule is a candidate follow-up (OQ-6). |
| R-11 | Windows/CI test limits: `.env`-never-opened, chmod-unreadable files, symlink creation, 5 s timing (DR-18) | The planner uses monkeypatched `open`/`read_bytes` to record opened paths and to raise `PermissionError`, `pytest.skip` when `os.symlink` fails, and a marked in-process timed `main()` call. |
| R-12 | File names with control characters, `-->` or backticks can break keys/markers; NFD vs NFC names give different keys across platforms (DR-15) | Rare; accepted. Worst case is persistent drift for that file. File names that are not valid UTF-8 can no longer crash `sync`: they are skipped with a warning (DR-22). Candidate follow-up: skip the other odd names with a warning and NFC-normalise keys. |
| R-13 | On 3.10, `add_subparsers()` is not required by default; `docsync sync ""` resolves to `.` (DR-17) | Implementation detail for the planner: `add_subparsers(dest="command", required=True)` and treat an empty/whitespace path as `path not found` (FR-16). No design change. |
| R-14 | CRLF checkouts of user docs pass `check` but are rewritten by `sync` once | Intended (section 4 notes); repo `.gitattributes` keeps the example LF. |
| R-15 | A non-UTF-8 `API.md` causes a `cannot read` error (exit 2) rather than a repair (DR-16) | Accepted; the error names the file. The user deletes it and re-runs `sync`. README notes this. |
| R-16 | Rendering collisions hide a few real changes: `def f()` vs `def f(none)` (if the no-parameter marker is backticked), a real control character vs its literal `\xNN` text in a docstring, and the docstring `"""Not Found"""` vs no docstring (DR-25) | Accepted: the cases are contrived, the drift is invisible only until the next real change to that item, and escaping `\` would make every regex docstring harder to read. Planner note: rendering the no-parameter marker as plain `none` (no backticks) avoids case (a) at no cost. |
| R-17 | On Windows, if `API.md` is read-only, `os.replace` fails (reported, exit 2) and the `finally` unlink of the copied-mode temp file also fails, masking the original error and leaving a `.API.md.*.tmp` file (DR-26) | Accepted: rare setup; the run still exits 2 with a `cannot write` error, the existing doc is untouched (A-11), and the hidden temp file can be deleted by hand. The DR-8 "no temp file remains" test must force failure without a read-only doc. |
| R-18 | `check_confined` and the subsequent read/replace are separate steps, so a link swapped in between (TOCTOU) is not detected | Accepted: local single-user tool; an attacker who can rewrite the project folder during a run already controls its content. |

### Open questions

- OQ-1 (resolved): The exclusion list is fixed (`venv`, `.venv`, `__pycache__`, `.git`, `site-packages`, `tests`, `docs`) and not configurable in this story. Configurable exclusions are a possible future enhancement (out of scope).
- OQ-2 (resolved): Blueprint `url_prefix` is not resolved; the decorator path is documented as written (A-8, out of scope).
- OQ-3 (resolved, confirm with PO): A syntax-error file only warns and does not change the exit code of `check` (A-16). Changing it later only affects `cli.py`.
- OQ-4 (resolved): `<path>` is the project folder positional argument.
- OQ-5 (resolved): Parameters are shown by name only (for example `x, y`), with no default values and no `=...` placeholder. Annotations are shown after sanitising (5.3). This document governs FR-3's acceptance example (DR-13).
- OQ-6 (open, low): Should `.env/`/`env/` virtualenvs be detected via `pyvenv.cfg` (R-10, DR-14)? Deferred; it would extend A-5.

## 11. Revision History

| Version | Change | Reason |
|---|---|---|
| v1 | Initial design. | - |
| v2 | OQ-1 resolved: exclusion list is fixed (`EXCLUDED_DIRS`), not configurable; configurable exclusions noted as a future enhancement, out of scope. Updated sections 5.2, 6, 10. | Human decision on OQ-1. |
| v2 | OQ-5 resolved: parameters rendered by name only (plus annotation if present); removed the `=...` default placeholder. Updated 5.2, 5.3, 5.4, 7, 9, 10. Clarifies FR-3's `x, y=1` example as `x, y`. | Human decision on OQ-5. |
| v3 | **DR-1:** added the `sanitize_annotation` whitelist (5.2, 5.3): `Annotated[T, ...]` -> `T`; every str/bytes/number literal and every call -> `...`. Updated sections 2 and 7; closed R-2; added R-8 and tests. | Annotation literals could leak secrets, violating FR-20. Human chose the sanitiser and kept annotations. |
| v3 | **DR-2:** `ast.parse`/`ast.unparse` run under `warnings.catch_warnings()` + `simplefilter("ignore")` (2, 5.3, 7, 8). | `SyntaxWarning` could print source lines. |
| v3 | **DR-3:** per-file catch extended to `RecursionError`/`MemoryError` around parse and Item building; new warning format; the top-level handler prints the exception type only (5.1, 5.3, 8). | Pathological files aborted the run; exception messages could leak content. |
| v3 | **DR-4:** `os.walk` `onerror` callback; `find_python_files` now returns `(files, warnings)` (5.1, 5.2, 8; R-9). | Unreadable directories were skipped silently. |
| v3 | **DR-5:** `check` also compares the normalised full text; new `DiffResult.layout_differs`; `docs/API.md not found` and layout-drift lines; `differ.diff` signature extended (4, 5.1, 5.2, 8, 9). | `check` and `sync` disagreed on what "in sync" means. |
| v3 | **DR-6:** split only on `\n`; docstring `\r` normalisation and control-character escaping; unsafe route paths/methods render `Not Found` (5.3, 5.4, 8). | Line-break characters broke idempotence and marker integrity. |
| v3 | **DR-7:** exact byte contract for section and document text, round-trip invariant, no trailing whitespace (5.4, 9). | Section text was under-specified. |
| v3 | **DR-8:** full atomic write recipe: `mkstemp`, binary write, fsync, close before replace, mode copy, temp cleanup, bounded Windows retry (2, 5.5; R-6). | The v2 recipe was not Windows-safe and lacked durability details. |
| v3 | **DR-9:** confinement check refuses a symlinked, junction or escaping `docs` directory before and after `mkdir`; new `DocsLinkError` (5.1, 5.2, 5.5, 8). | Writes could escape the project root. |
| v3 | **DR-10:** prune symlinked and junction directories; resolve-inside-root check applied to every file (2, 3.2, 8, 9; R-4). | `followlinks=False` does not cover NTFS junctions. |
| v3 | **DR-11:** `.gitattributes` (`*.md text eol=lf`) added to the layout; "unchanged" defined as byte equality for `sync` and normalised-text equality for `check`; FR-21/FR-22 tests use a fresh `tmp_path` (3.2, 4, 6, 8, 9; R-14). | `autocrlf` checkouts broke byte-equality tests. |
| v3 | **DR-12:** `cli.main` reconfigures stdout/stderr with `errors="backslashreplace"` before any output (3.2, 8). | Non-ASCII names crashed legacy Windows consoles. |
| v3 | **DR-13:** authority note at the top, plus 5.3, section 9 (FR-3 row and test list) and OQ-5, now state that this document governs FR-3: `def a(x, y=1)` renders `x, y`, and planning and tests must follow this, not the `x, y=1` wording. `requirements.md` is unchanged by human decision. | FR-3 acceptance text contradicted OQ-5. |
| v3 | **DR-14..DR-20** accepted as documented risks without redesign: DR-14 -> R-10 and OQ-6; DR-15 -> R-12; DR-16 -> R-15 (decode error mapped to the existing `cannot read` row); DR-17 -> R-13; DR-18 -> R-11; DR-19 -> R-7 (extended); DR-20 -> R-3 (extended). | Human decision: accept Low findings as risks. |
| v4 | **DR-21:** new `docfile.check_confined(root)` called by the CLI in **both** commands right after path validation and before `read_existing`, and reused by `write_atomic` before and after `mkdir`. It also refuses when `docs/API.md` itself is a symlink/junction. Refusal message is now `Error: refusing to follow link: <path>/docs` or `.../docs/API.md`, exit 2; this also covers `sync` whose output is unchanged. Updated 3.2, 4 (sequence and notes), 5.1, 5.2, 5.5, 7, 8, 9; added R-18 (TOCTOU) and tests. | Confinement covered writes only; `check` and unchanged `sync` read through linked `docs`/`API.md`, and a linked `API.md` was silently replaced. Human decision: fix. |
| v4 | **DR-22:** 5.4 rule 2 also escapes lone surrogates (`\udXXX`); the single-line check renders a value with a surrogate as `Not Found`; the scanner skips files whose relative path is not valid UTF-8 with a new warning. Updated 3.2, 5.1, 5.4, 8, 9; R-12 wording corrected; tests added. | Lone surrogates made `document.encode("utf-8")` fail, so `sync` failed permanently for the whole project. Human decision: fix. |
| v4 | **DR-23:** the scanner skips symlinked files (`os.path.islink`), so `config.py -> .env` is never opened. Updated 2, 3.2, 5.6, 7, 8, 9; test added. | Link-name suffix and in-root checks let the extractor open `.env` through a `*.py` link, breaking FR-2/A-4. Human decision: simplest option, consistent with R-4. |
| v4 | **DR-24:** per-file handler is now `except SyntaxError` then `except Exception` (catch-all, type-only warning) around parsing and Item building; `syntax error` without a line suffix when `lineno` is `None`; `Annotated` slice rule defined (`Annotated[int]` -> `int`, `Annotated[()]` -> `...`). Updated 3.2, 5.1, 5.3, 8, 9; tests added. The cosmetic `....bar` rendering (DR-24 c) is not changed. | Malformed annotations and unexpected exception types aborted the whole run; `line None` could be printed. Human decision: fix (a) and (b). |
| v4 | **DR-25:** accepted as documented risk R-16, no redesign. | Human decision: contrived collisions; low impact. |
| v4 | **DR-26:** accepted as documented risk R-17, no redesign. | Human decision: rare Windows read-only case; error still reported and doc untouched. |
| v4 | **DR-27:** new section 5.6 defines `scanner.is_link_or_junction` (islink, then `os.path.isjunction` on 3.12+, else a `realpath` comparison for directories on 3.10/3.11), shared by scanner pruning and `check_confined`. Junction tests (Windows `_winapi.CreateJunction`, in-root and outside-root, a junction `docs`, and a fallback variant with `isjunction` removed) and a POSIX symlinked-directory test added to section 9. Updated 2, 3.1, 3.2, 5.2, 8, 9. Module layout unchanged. | The 3.10/3.11 junction mechanism was defined only for `docs` and was untested. Human decision: fix. |
