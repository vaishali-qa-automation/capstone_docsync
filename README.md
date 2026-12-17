# DocSync

A small Python command line tool that keeps API documentation in sync with the code.
It scans a project, extracts public module-level functions and Flask routes, and
generates or verifies `docs/API.md`. It never imports or runs your code and has no
runtime dependencies.

## Install

Requires Python 3.10 or newer.

```bash
pip install -e .
```

## Usage

Generate or update `<path>/docs/API.md`:

```bash
docsync sync examples/sample_app
```

Sample output (the first run on a project without a doc prints `Wrote docs/API.md`
and `5 added, 0 updated, 0 removed` for the sample):

```
docs/API.md is up to date
0 added, 0 updated, 0 removed
```

Check that the doc matches the code without writing anything:

```bash
docsync check examples/sample_app
```

Sample output:

```
Docs are in sync
0 added, 0 updated, 0 removed
```

When the doc is stale, `check` lists `Missing from docs`, `Outdated in docs` and
`Removed from code` entries (one `- file.py::name` per line), a layout line when the
file layout differs, and a summary.

You can also run the tool as a module:

```
python -m docsync sync <path>
python -m docsync check <path>
```

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Success: `sync` finished, or `check` found the docs in sync |
| 1 | `check` found differences (or `docs/API.md` is missing) |
| 2 | Error: bad path, unreadable or unwritable doc, refused link, unexpected failure |

Warnings (for example a file skipped because of a syntax error) go to stderr and do
not change the exit code.

## Output format

`docs/API.md` has one section per public function or route, delimited by
`<!-- docsync:begin file.py::name -->` and `<!-- docsync:end -->` markers. Each
section lists the type, source file, routes, parameter names (with annotations, never
default values) and the docstring, or `Not Found` when it is missing. The file is
written with LF line endings and no line numbers, so unchanged code produces
identical bytes.

## CI usage

Add `docsync check .` to your pipeline; it exits 1 when `docs/API.md` is out of date.

## Known limitations

- Routes are detected syntactically: decorators named `route`, `get`, `post`, `put`,
  `delete` or `patch` called on any object (R-1).
- Do not put secrets in docstrings or route paths; they are copied into the doc (R-3).
- Run `check` with the same Python minor version as in CI; annotation rendering can
  differ between versions (R-7).
- Forward references and string annotations render as `...` (R-8).
- Virtual environments must be named `.venv` or `venv` to be skipped (R-10).
- The excluded folders are fixed: `venv`, `.venv`, `__pycache__`, `.git`,
  `site-packages`, `tests`, `docs`. Symlinks, junctions and hard-linked `.py` files
  are skipped.
- If `docs/API.md` is not valid UTF-8, delete it and run `sync` again (R-15).
- Parameters render as names only: `def a(x, y=1)` is shown as `x, y`; defaults are
  never copied (FR-3).
- A route path that is not a plain single-line string literal renders as `Not Found`.
  Two definitions with the same file and function name keep the last one, with a
  warning (R-16).
- Writes are confined to `<path>/docs/API.md`; a linked `docs` or `API.md` is refused.
  A race that swaps the folder for a link during a run is not fully prevented (R-18).
- `docs/API.md` is owned by the tool: manual edits are overwritten by `sync`.
