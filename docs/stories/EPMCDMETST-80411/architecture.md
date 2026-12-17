# Architecture: docsync - documentation generated and kept in sync with code (EPMCDMETST-80411)

Status: Design (v2, human feedback on OQ-1 and OQ-5 applied; see Revision History). Input: `requirements.md` (approved, A-1..A-16, OQ-1..OQ-4).

## 1. Context and Goals

`docsync` is a small local Python CLI. It reads a project folder, statically extracts public module-level functions and Flask routes from `.py` files, and either writes `<path>/docs/API.md` (`sync`) or reports drift against it (`check`).

Goals:
- G-1 Correctness: one section per item, stable order, honest **Not Found** for unknown values (FR-3..FR-8).
- G-2 Safe by construction: `ast` only, never import or execute; never open non-`.py` files; no default values in output (FR-2, FR-19, FR-20, FR-24).
- G-3 Deterministic and idempotent output, so `check` can compare text exactly (FR-10, FR-11, FR-21).
- G-4 Minimal: standard library only, about 7 small modules, no config file.

Non-goals: see requirements section 5 (classes/methods, Blueprint prefixes, other frameworks, preserving hand-written content).

## 2. Technology Choices

| Concern | Choice | Rationale | Rejected alternatives |
|---|---|---|---|
| Language/runtime | Python 3.10+, stdlib only (A-2) | Required; no supply-chain surface | Click/Typer (third-party), Jinja2 for rendering (unnecessary) |
| CLI parsing | `argparse` with subparsers | Stdlib; gives exit code 2 on usage errors for free (A-1) | `sys.argv` hand-parsing (more error-prone) |
| Code analysis | `ast.parse` on file bytes + `ast.get_docstring` + `ast.unparse` for annotations | Never executes code (FR-19); `ast.parse(bytes)` honours PEP 263 encoding cookies | `importlib`/`inspect` (executes code), regex (fragile), `tokenize` (too low-level) |
| File discovery | `os.walk(root, followlinks=False)` with in-place pruning of excluded dirs | Prunes before descent (fast, A-10); never follows directory symlinks (FR-24, no cycles) | `Path.rglob("*.py")` (cannot prune; follows links in some versions) |
| Doc format / section identity | Markdown with HTML-comment markers `<!-- docsync:begin KEY -->` / `<!-- docsync:end -->` around each section | Invisible when rendered; makes the doc reliably parseable for per-section diff (FR-10..FR-12) | Parsing Markdown headings (ambiguous with docstring content); a sidecar JSON state file (second source of truth, extra file written) |
| Diff | Exact string comparison of each rendered section keyed by item key (A-9) | Rendering is deterministic, so "content differs" == "strings differ" | `difflib` similarity (not needed; we only classify) |
| Atomic write | `tempfile.NamedTemporaryFile(dir=docs_dir, delete=False)` then `os.replace` (A-11) | Same-filesystem rename is atomic on POSIX and Windows | Direct `write_text` (can leave partial file) |
| Packaging | `pyproject.toml`, setuptools build backend, console script `docsync = docsync.cli:main`, plus `python -m docsync` | Standard; setuptools is build-time only, not a runtime dependency | Poetry/hatch (extra tooling) |
| Tests | pytest (dev-only dependency), fixtures built in `tmp_path` | Required by NFR Maintainability | unittest (more verbose) |

## 3. Components

### 3.1 Component diagram

```mermaid
flowchart LR
    User([Developer / CI]) --> CLI
    subgraph docsync package [src/docsync]
        CLI[cli.py<br/>argparse, path validation,<br/>orchestration, output, exit codes]
        SCAN[scanner.py<br/>find .py files,<br/>exclusions, symlink guard]
        EXT[extractor.py<br/>ast parse, functions,<br/>Flask routes]
        MOD[models.py<br/>Item, DiffResult]
        REN[renderer.py<br/>render section and document]
        DOC[docfile.py<br/>read and parse existing API.md,<br/>atomic write]
        DIFF[differ.py<br/>classify added / updated / removed]
    end
    CLI --> SCAN
    CLI --> EXT
    CLI --> REN
    CLI --> DOC
    CLI --> DIFF
    EXT --> MOD
    REN --> MOD
    DIFF --> MOD
    SCAN -. reads dir entries .-> FS[(Project folder)]
    EXT -. reads .py bytes only .-> FS
    DOC -. reads/writes docs/API.md only .-> FS
```

### 3.2 Responsibilities

| Component | Responsibility | Must not |
|---|---|---|
| `cli.py` | Build argparse parser (`sync <path>`, `check <path>`); validate path; call scanner, extractor, renderer, docfile, differ; print warnings to stderr and results to stdout (A-14); return exit code | Contain parsing/rendering logic |
| `__main__.py` | `raise SystemExit(main())` for `python -m docsync` | - |
| `scanner.py` | Walk the root; prune `EXCLUDED_DIRS`; return sorted `.py` file paths whose resolved path is inside the root | Open any file; follow directory symlinks |
| `extractor.py` | For each file: read bytes, `ast.parse`, collect module-level `FunctionDef`/`AsyncFunctionDef` with public names; detect Flask route decorators; build `Item`s; produce warnings for unreadable/syntax-error files | Import or execute code; store default values; include source text in warnings |
| `models.py` | Frozen dataclasses `Item`, `Route`, `DiffResult`; constant `NOT_FOUND = "Not Found"` | - |
| `renderer.py` | Turn an `Item` into its exact section text; assemble the whole document (header + sorted sections, or empty notice) | Emit timestamps, absolute paths, line numbers, or default values |
| `docfile.py` | Read existing `docs/API.md` (if any) with newline normalisation; parse marker-delimited sections into `{key: text}`; atomic write with `\n` line endings | Write anywhere except `<root>/docs/API.md` |
| `differ.py` | Compare expected `{key: text}` with existing `{key: text}`; return sorted added/updated/removed key lists | Do I/O |

Planned layout (for the planner):

```
pyproject.toml
README.md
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
    C->>C: validate path (exists, is dir) else stderr error, exit 2
    C->>S: find_python_files(root)
    S-->>C: sorted relative .py paths
    C->>E: extract_items(root, files)
    E-->>C: items, warnings
    C->>C: print warnings to stderr
    C->>R: render_sections(items) and render_document(items)
    R-->>C: expected {key: section}, full document text
    C->>F: read_sections(root)
    F-->>C: existing {key: section} (empty if no file), existing full text or None
    C->>D: diff(expected, existing)
    D-->>C: DiffResult(added, updated, removed)
    alt sync
        C->>F: write_atomic(root, document) only if text differs from existing
        F-->>C: ok or OSError (stderr error, exit 2)
        C-->>U: stdout summary "N added, N updated, N removed", exit 0
    else check
        alt no differences
            C-->>U: "Docs are in sync" + summary, exit 0
        else differences
            C-->>U: grouped listing + summary, exit 1
        end
    end
```

Notes:
- `check` never calls `write_atomic` (FR-12).
- `sync` skips the write when the rendered document equals the existing text byte-for-byte, which keeps re-runs side-effect free (FR-21).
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
| `check`, differences (incl. missing doc) | grouped listing (below), then summary | warnings | 1 |
| Unknown subcommand / missing `<path>` | - | argparse usage | 2 |
| Path missing or not a directory | - | `Error: path not found: <path>` / `Error: not a directory: <path>` | 2 |
| `<path>/docs` exists but is not a directory, or doc unreadable, or write fails | - | `Error: cannot write <path>/docs/API.md: <reason>` (or `cannot read`) | 2 |

Drift listing format (`check`), groups always in this order, each line `KEY` = `relative/path.py::name`:

```
Missing from docs (1):
  - app.py::create_user
Outdated in docs (1):
  - utils.py::add
Removed from code (1):
  - utils.py::old_helper
1 added, 1 updated, 1 removed
```

Empty groups are omitted. Warning format: `Warning: skipped <relpath>: <reason>` where reason is `syntax error at line N` or `cannot read file (<OSError strerror>)` or `cannot decode file`. The `SyntaxError.text` (source line) is never printed.

### 5.2 Internal Python interfaces

```python
# models.py
NOT_FOUND = "Not Found"

@dataclass(frozen=True)
class Route:
    methods: tuple[str, ...]   # e.g. ("GET",), ("POST", "PUT"); ("Not Found",) if not literal
    path: str                  # literal string or NOT_FOUND

@dataclass(frozen=True)
class Item:
    rel_path: str              # POSIX style, relative to root
    name: str
    lineno: int                # ordering only; never rendered
    is_async: bool
    params: tuple[str, ...]    # names only (+ annotation), never defaults, e.g. ("x", "y: int", "*args")
    docstring: str | None      # None -> rendered as NOT_FOUND
    routes: tuple[Route, ...]  # empty -> plain function

    @property
    def key(self) -> str: ...  # f"{rel_path}::{name}"

@dataclass(frozen=True)
class DiffResult:
    added: tuple[str, ...]; updated: tuple[str, ...]; removed: tuple[str, ...]
    @property
    def in_sync(self) -> bool: ...

# scanner.py
# Fixed list, not configurable in this story (OQ-1 resolved).
EXCLUDED_DIRS = frozenset({"venv", ".venv", "__pycache__", ".git", "site-packages", "tests", "docs"})
def find_python_files(root: Path) -> list[Path]: ...       # sorted by POSIX relative path

# extractor.py
def extract_items(root: Path, files: list[Path]) -> tuple[list[Item], list[str]]: ...  # items, warnings

# renderer.py
def render_section(item: Item) -> str: ...
def render_sections(items: list[Item]) -> dict[str, str]: ...   # key -> section text
def render_document(items: list[Item]) -> str: ...

# docfile.py
def doc_path(root: Path) -> Path: ...                           # root / "docs" / "API.md"
def read_existing(root: Path) -> str | None: ...                # None if file absent; raises OSError
def parse_sections(text: str) -> tuple[dict[str, str], list[str]]: ...  # sections, warnings
def write_atomic(root: Path, text: str) -> None: ...            # raises OSError

# differ.py
def diff(expected: dict[str, str], existing: dict[str, str]) -> DiffResult: ...

# cli.py
def main(argv: list[str] | None = None) -> int: ...
```

### 5.3 Extraction rules

- Only direct children of `ast.Module.body` that are `FunctionDef`/`AsyncFunctionDef` with names not starting with `_` (A-7).
- Parameters, in signature order: positional-only, `/` marker, regular, `*args` or bare `*`, keyword-only, `**kwargs`. Each shown by name only: `name`, or `name: <ast.unparse(annotation)>` when annotated (`*args`/`**kwargs` keep their star prefix). Default values are never shown, and there is no `=...` placeholder or other marker that a default exists. The `args.defaults`/`kw_defaults` nodes are never read, so no default expression reaches the model (FR-20, A-3; OQ-5 resolved).
  - This clarifies FR-3's acceptance example: for `def a(x, y=1)` the extracted and rendered parameter list is `x, y`. Defaults are never shown.
- Docstring: `ast.get_docstring(node, clean=True)`; `None` or empty/whitespace-only -> `NOT_FOUND` (A-12).
- Route decorator: an `ast.Call` whose `func` is an `ast.Attribute` with `attr` in `{route, get, post, put, delete, patch}` (A-8). Bare `@app.route` without a call is not a route.
  - Path: first positional arg, else keyword `rule`; must be `ast.Constant` of type `str`, else `NOT_FOUND`.
  - Methods: for `route`, keyword `methods` as a list/tuple of `str` constants, uppercased, de-duplicated in declared order; absent -> `("GET",)` (FR-5); present but not a literal list of strings -> `(NOT_FOUND,)`. For shortcuts, the method is the attribute name uppercased.
  - Multiple route decorators -> one `Item` with several `Route`s in decorator order (A-8, FR-6).
- Duplicate key in one file (function redefined): keep the last definition (matches Python semantics) and emit a warning; ordering uses the kept definition's line.
- Ordering: sort by `(rel_path, lineno, name)`; `name` is the documented tie-break (FR-8, A-6).

### 5.4 Document format (contract between renderer and docfile)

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

- `Type` is `function`, `async function`, `route` or `async route`. `Routes` line only for routes; methods joined by `, `, one `METHODS path` entry per route joined by `; `.
- `Parameters` lists names only (with annotation if present), each in backticks, joined by `, `, in signature order. Here `notify` has a default in code (`notify=True`), which is not shown.
- `Parameters` shows `none` when the function takes no parameters (an empty list is a known value, not Not Found).
- Docstring lines are indented by 4 spaces (Markdown indented code block). This avoids fence-collision with backticks in docstrings and guarantees no docstring line can begin with a marker.
- No line numbers in sections, so adding code above an item does not mark it updated (FR-10).
- Empty project body: `_No public functions or routes found: Not Found_` (FR-18).
- Line endings always `\n`, UTF-8, file ends with a single `\n` (FR-21, Portability).
- Parser recognises markers only as whole lines matching `^<!-- docsync:begin (.+) -->$` and `^<!-- docsync:end -->$`. Text outside markers is ignored. An unterminated or duplicate section is ignored with a warning (the item then shows as added/updated and the next `sync` repairs the file).

## 6. Configuration

None. No config file, environment variables or flags beyond the subcommand and `<path>`. Exclusions are the fixed constant `EXCLUDED_DIRS` (`venv`, `.venv`, `__pycache__`, `.git`, `site-packages`, `tests`, `docs`; A-5); they are not configurable in this story (OQ-1 resolved). Configurable exclusions (for example an `--exclude` flag) are a possible future enhancement and out of scope. Output location is fixed at `<path>/docs/API.md` (A-13).

## 7. Secrets Handling

- Only files with the exact suffix `.py` are opened (scanner returns only those; extractor opens only what scanner returns). `.env` and every other file are never opened (FR-2, A-4).
- Default values are never read into or stored in `Item`, and nothing about them is rendered; parameters appear by name (and annotation) only (FR-20).
- Warnings never include source text (`SyntaxError.text` is discarded) or file contents; only relative path, line number and reason.
- Docstrings are reproduced as written; that is the documented intent (A-12). A secret placed in a docstring would be published; this is noted as a risk (R-3), not filtered.
- No network access, no logging to files, no environment variables read.

## 8. Error Handling Strategy

| Case | Detection | Behaviour | Exit |
|---|---|---|---|
| Path missing / not a directory | `Path.exists()` / `is_dir()` before any other work | stderr error naming path and reason; no file created (FR-16) | 2 |
| Usage error | argparse | usage to stderr | 2 |
| Unreadable `.py` (permissions, locked) | `OSError` on `read_bytes` | warning, skip file, continue (FR-17, A-16) | unchanged |
| Syntax error / null bytes / bad encoding | `SyntaxError`, `ValueError` (incl. `UnicodeDecodeError`) from `ast.parse` | warning, skip file, continue | unchanged |
| Empty repo / no public items | items list empty | `sync` writes header + empty notice; `check` compares as usual (FR-18) | 0 (sync) |
| `docs/API.md` missing on `check` | `read_existing` returns `None` | existing = `{}`; all items listed as missing (FR-14) | 1 |
| `docs/API.md` missing on `sync` | same | create `docs/` (`mkdir(parents=True, exist_ok=True)`) and write (FR-9) | 0 |
| Existing doc unreadable | `OSError` | stderr error | 2 |
| Existing doc malformed / hand-edited | parser warnings | affected items counted as added/updated; `sync` overwrites whole file (A-13) | per diff |
| `docs` exists as a file / write fails | `OSError` from mkdir/temp/replace | remove temp file, stderr error; existing doc untouched (A-11) | 2 |
| Value not statically known (path, methods, docstring) | non-literal AST node / `None` | rendered as `Not Found` (FR-7) | - |
| Symlinked file resolving outside root | `resolve().is_relative_to(root.resolve())` false | silently skipped (FR-24) | - |
| Unexpected exception | top-level `try` in `main` | stderr `Error: unexpected failure: <type>: <msg>`, no traceback content from scanned files | 2 |

## 9. Traceability

| Req | Components | Mechanism |
|---|---|---|
| FR-1 | cli | argparse subparsers `sync`, `check`; usage errors exit 2 |
| FR-2 | scanner, extractor | suffix filter `.py`; `EXCLUDED_DIRS` pruning |
| FR-3 | extractor, renderer | module-level public defs; parameters by name only (5.3), so `def a(x, y=1)` documents `x, y` |
| FR-4 | extractor, renderer | route decorator rules 5.3 |
| FR-5 | extractor | default `("GET",)` |
| FR-6 | extractor | one `Item` per function; routes attached to it |
| FR-7 | models, extractor, renderer | `NOT_FOUND` constant |
| FR-8 | renderer, cli | sort `(rel_path, lineno, name)`; fixed output path |
| FR-9 | docfile | `mkdir(parents=True, exist_ok=True)` |
| FR-10 | renderer, differ, docfile | deterministic sections, no line numbers, write only if changed |
| FR-11 | differ | key-based classification |
| FR-12 | cli, differ | grouped listing; no write in `check`; exit 1 |
| FR-13 | cli | `Docs are in sync`, exit 0 |
| FR-14 | docfile, differ | missing file -> empty existing map |
| FR-15 | cli | summary line on every successful run |
| FR-16 | cli | early validation, exit 2 |
| FR-17 | extractor, cli | warn-and-skip, stderr |
| FR-18 | renderer | header + empty notice |
| FR-19 | extractor | `ast.parse` only, no import |
| FR-20 | extractor, renderer | defaults never read or stored; name only, no `=...` placeholder |
| FR-21 | renderer, docfile | no timestamps, `\n`, UTF-8, skip identical write |
| FR-22 | (repo content) examples/ | generated by the tool, verified by `check` in tests |
| FR-23 | (repo content) README.md | usage and exit codes |
| FR-24 | scanner | `followlinks=False`; file symlink resolve check |
| NFR Security | scanner, extractor, docfile | sections 7 and 8 |
| NFR Performance | scanner, extractor | pruned walk, single parse per file, no imports |
| NFR Reliability | cli, docfile | error table section 8; atomic write |
| NFR Maintainability | all | one concern per module; pytest per module + CLI end-to-end |
| NFR Portability | renderer, scanner, docfile | POSIX relative paths, `\n` endings, UTF-8 |

## 10. Risks and Open Questions

### Risks

| ID | Risk | Mitigation |
|---|---|---|
| R-1 | Syntactic route detection gives false positives (e.g. `@cache.get(...)`, `requests`-style objects) or misses routes registered via `add_url_rule` | Accepted per A-8; documented in README. |
| R-2 | Annotations are rendered via `ast.unparse` and could contain literals (e.g. `Literal["x"]`) | Annotations are type information, not defaults; acceptable. Reviewer may choose to drop annotations if stricter redaction is wanted. |
| R-3 | Secrets written inside docstrings would be published | Out of scope to filter; README advises not to put secrets in docstrings. |
| R-4 | Not following directory symlinks at all is stricter than FR-24 (which only forbids escaping the root) | Deliberate: simpler, avoids cycles and double-counting. Files reachable through an in-root dir symlink are normally reachable directly. |
| R-5 | Users hand-edit `API.md`; edits are lost on `sync` | A-13 (tool-owned file); header comment warns. |
| R-6 | `os.replace` on Windows can fail if `API.md` is open in another program | Reported as error, exit 2, existing doc untouched. |
| R-7 | Python version differences in `ast.unparse` output could change annotation text across versions, causing spurious "updated" | Pin minimum 3.10; note in README that the doc should be generated with the same Python minor version as CI. |

### Open questions

- OQ-1 (resolved): The exclusion list is fixed (`venv`, `.venv`, `__pycache__`, `.git`, `site-packages`, `tests`, `docs`) and not configurable in this story. Configurable exclusions are a possible future enhancement (out of scope); `EXCLUDED_DIRS` is a single constant, so that would be a small change.
- OQ-2 (resolved): Blueprint `url_prefix` is not resolved; the decorator path is documented as written (A-8, out of scope).
- OQ-3 (resolved, confirm with PO): A syntax-error file only warns and does not change the exit code of `check` (A-16). Carried for confirmation because CI users may prefer a hard failure; changing it later only affects `cli.py`.
- OQ-4 (resolved): `<path>` is the project folder positional argument.
- OQ-5 (resolved): Parameters are shown by name only (for example `x, y`), with no default values and no `=...` placeholder. This clarifies FR-3's acceptance example `x, y=1`: the parameter list is `x, y` and defaults are never shown (consistent with FR-20/A-3). Annotations are still shown (see R-2).

## 11. Revision History

| Version | Change | Reason |
|---|---|---|
| v1 | Initial design. | - |
| v2 | OQ-1 resolved: exclusion list is fixed (`EXCLUDED_DIRS`), not configurable; configurable exclusions noted as a future enhancement, out of scope. Updated sections 5.2, 6, 10. | Human decision on OQ-1. |
| v2 | OQ-5 resolved: parameters rendered by name only (plus annotation if present); removed the `=...` default placeholder. Updated `Item.params` contract (5.2), extraction rules (5.3), document format example (5.4), secrets handling (7), traceability for FR-3/FR-20 (9), and OQ-5 (10). Clarifies FR-3's `x, y=1` example as `x, y`. | Human decision on OQ-5. |
