# Code Review: EPMCDMETST-80411 (docsync)

VERDICT: PASS

Scope: `git diff main...HEAD` for `src/`, `tests/`, `examples/`, `README.md`, `pyproject.toml`, `.gitattributes`. Checked against `requirements.md`, `architecture.md` v4 (governs FR-3) and `impl-plan.md`.

Commands run (Windows, Python 3.14.10, the only interpreter installed):
- `py -m pytest -q -rs`: **262 passed, 26 skipped**. Skip reasons: 15 x "cannot create directory symlinks here", 7 x "cannot create file symlinks here", 2 x "cannot create a non-UTF-8 file name here", 2 x "POSIX modes". All 13 junction tests (including the 3.10/3.11 fallback variants) ran and passed.
- `py -m ruff check src tests`: all checks passed.
- `py -m pip_audit`: **not run** (module not installed).
- Throwaway probes run in a temp directory outside the repo (no repo files changed). Results are cited in the findings below.

## Blocking findings

None. Every FR and NFR is implemented as `architecture.md` v4 specifies. The findings below are non-blocking, but F-1 and F-2 should be resolved or explicitly accepted before the PR.

## Non-blocking findings

### F-1 (Medium): symlink security tests never executed in this environment, and there is no CI
- Where: `tests/conftest.py:26-29`, `tests/conftest.py:38-41`. These affect 22 tests in `tests/integration/test_check.py`, `test_sync.py`, `test_scenarios.py`, `tests/test_docfile_confine.py`, `test_docfile_write.py`, `test_scanner.py` and `test_scanner_links.py`.
- The DR-21 and DR-23 guarantees (linked `docs`/`API.md` refused and its target never opened; `config.py -> .env` never opened) are only verified by tests that `pytest.skip` here. The code looks correct on reading (`docfile.check_confined`, `scanner.py:87`), and junction coverage did run. Still, this run did not execute any test for symlinked files or for symlinked `docs`/`API.md`. The repo has no CI configuration (`.github/` is absent).
- Fix: in phase 07, run the suite on Linux, or on Windows with Developer Mode or symlink privilege, and record that the 22 tests passed rather than skipped. Optionally add a CI workflow (Linux plus Windows, Python 3.10 and 3.14) in a follow-up.

### F-2 (Medium): Flask routes whose function name starts with `_` are silently dropped
- Where: `src/docsync/extractor.py:172-174`.
- Probe: `@app.route("/secret-admin")` on `def _admin()` produced no section and no warning. FR-4 says "every Flask route", but architecture 5.3 applies the A-7 underscore filter to all items. So the code conforms to the governing architecture, yet a real HTTP endpoint goes undocumented.
- Fix: no code change is required by the architecture. Add a Known-limitations bullet to `README.md` (for example "Route handlers whose name starts with `_` are not documented"), and raise it with the PO as an open question.

### F-3 (Medium): excluded-directory match is case-sensitive, so on Windows the output folder itself is scanned when it is named `Docs`
- Where: `src/docsync/scanner.py:81` (`d not in EXCLUDED_DIRS`).
- Probe on Windows: a project with `Docs/conf.py`, `Tests/t.py` and `Venv/v.py` documented all three (`4 added`). The doc was written into that same `Docs/` folder, because `root / "docs"` is the same directory on a case-insensitive filesystem. This contradicts A-5, which excludes `docs` because it holds output only. For example, a Sphinx `Docs/conf.py` with `def setup(app)` would be documented.
- Fix: compare `os.path.normcase(d)` against a normcased `EXCLUDED_DIRS`. This changes nothing on POSIX. Add a Windows-only test with `Docs/` and `Tests/`. If this is kept as is, document it in the README instead.

### F-4 (Low): stderr warnings are discarded when the existing doc cannot be read
- Where: `src/docsync/cli.py:90-93`. `_read_doc` raises before the warning loop.
- Probe: with `bad.py` (syntax error) and a non-UTF-8 `API.md`, `check` printed only `Error: cannot read ...: not valid UTF-8`. The `skipped bad.py` warning was lost.
- Fix: print the scanner and extractor warnings before calling `_read_doc`, then print the parse warnings after it.

### F-5 (Low): HTTP method strings are not stripped
- Where: `src/docsync/extractor.py:120-124`.
- Probe: `methods=[" get", "post "]` rendered ``- **Routes:** ` GET, POST  /a` ``. This is deterministic and causes no FR breach, but the output is odd.
- Fix: use `text.strip().upper()`, or render `Not Found` when `text != text.strip()`.

### F-6 (Low): README says warnings do not change the exit code, but a syntax error does change the result of `check`
- Where: `README.md:64-65`.
- A file skipped for a syntax error loses its items. `check` therefore lists them under "Removed from code" and exits 1, and `sync` deletes their sections. This is consistent with A-16 ("not on their own") and R-9, but the README wording suggests otherwise.
- Fix: add one sentence: "Items from a skipped file are treated as removed: `check` reports them and `sync` deletes their sections."

### F-7 (Low): README cites the wrong risk ID and omits some limitations
- Where: `README.md:96-97`. The duplicate-definition sentence cites R-16, but R-16 covers rendering collisions.
- Fix: correct the reference. Also add F-2 and F-3 (if accepted) and the hard-link skip warning text.

### F-8 (Low): a non-regular `.py` entry on POSIX can hang the run
- Where: `src/docsync/scanner.py:83-98`. Any entry in `filenames` with a `.py` suffix is accepted.
- A FIFO named `x.py` would make `Path.read_bytes()` in `extractor.py:197` block forever. Linked files and directories are already excluded.
- Fix: skip entries whose `os.lstat(...).st_mode` is not `S_ISREG`. You can reuse the `lstat` already done in `_has_multiple_hard_links`.

### F-9 (Info): the "tabs kept" test does not reflect end-to-end behaviour
- Where: `tests/test_renderer_escape.py:49`.
- The test calls `normalise_docstring` directly. In the real pipeline, `ast.get_docstring(clean=True)` expands tabs first (probe: `a\tb` became `a       b`). This is not a requirement breach, since A-12 says "as-is" after cleaning.
- Fix: rename the test or add a comment. Optionally add an end-to-end assertion that documents the tab expansion.

### F-10 (Info): some error-path assertions are weak
- Where: `tests/integration/test_sync.py:182` and `tests/integration/test_check.py:127`. Both assert only `err.startswith("Error: cannot read ")`.
- Fix: assert the full message (`... : not valid UTF-8\n`), as other tests in these files already do.

## Area coverage

1. **Correctness vs requirements and architecture.**
   - FR-1: argparse with `required=True`. `--help` returns 0 and usage errors return 2.
   - FR-2: `.py` suffix only; the scanner opens nothing.
   - FR-3: `x, y` with no defaults, per DR-13.
   - FR-4 to FR-6: routes and shortcuts handled, `GET` default, one item per function.
   - FR-7: `Not Found` for a missing docstring, non-literal path or non-literal methods.
   - FR-8: sort by `(rel_path, lineno, name)`.
   - FR-9 and FR-10: `mkdir`; only the changed section differs (tested line by line).
   - FR-11 to FR-15: `differ.py` and `cli.py` match 5.1 exactly, including the layout line and the "not found" first line.
   - FR-16: validated before any I/O; whitespace-only paths are handled.
   - FR-17: per-file `SyntaxError` and catch-all handlers; warnings carry the type only, with no source text.
   - FR-18: empty notice.
   - FR-19: `ast` only.
   - FR-20: `defaults`/`kw_defaults` are never read, and the whitelist sanitiser matches 5.3.
   - FR-21: byte contract and binary write.
   - FR-22: example regenerated byte-identical in `tmp_path`.
   - FR-23: README.
   - FR-24: links and junctions pruned; files resolved inside the root.
   - Check/sync agreement: if `sync` reports "up to date" (`raw == document` bytes), then `check` is in sync. The only reverse gap is CRLF or lone-CR input, which is intended (architecture section 4).
   - Exceptions: F-2 and F-3.
2. **Security.**
   - Never executes code; no defaults or literals in output.
   - Marker injection is prevented: docstring lines are always indented 4 spaces, and markers must match whole lines (`docfile.py:14,64,68`).
   - Lone surrogates and control characters are escaped; unsafe single-line values become `Not Found`.
   - `check_confined` runs before any read in both commands and again before and after `mkdir`.
   - Unexpected exceptions print the type only.
   - Residual risks R-12 (backtick or `::` in file names; the probe showed `` we`ird.py `` breaks the Markdown but stays in sync) and R-18 (TOCTOU) were accepted at design.
   - See F-1 for test execution.
3. **Error handling.**
   - Missing path, a file given as the path, unreadable or undecodable `.py`, nested-expression `RecursionError`, unreadable directory, missing doc, non-UTF-8 doc, `docs` as a regular file, replace failure with temp cleanup, and Windows `PermissionError` retry are all handled with the specified messages and exit codes.
   - See F-4 and F-8 for gaps.
4. **Test coverage.**
   - Happy paths and the "Not Found" and missing-field cases are covered: missing docstring, non-literal path and methods, empty project, missing doc, and zero items with no doc.
   - Valid fixtures assert empty stderr (DR-29).
   - Gaps: F-1, F-9 and F-10. Python 3.10 and 3.11 were not run because only 3.14 is installed; the 3.10/3.11 junction fallback is exercised only through `monkeypatch.delattr`.
5. **Code clarity.** Modules are small and single-purpose and match the 3.2 responsibilities. Names are clear. The hard-link guard (T-23, DR-30) is an approved addition not listed in the architecture.
6. **DRY.**
   - `is_unsafe_char` and `single_line_value` are shared in `models.py`; `is_link_or_junction` is shared by the scanner and docfile; one `_analyse` serves both commands.
   - Minor duplication: `cli._read_doc` and `cli._write_doc` repeat the `DocsLinkError` re-raise pattern. This is acceptable.
7. **Dependency safety.**
   - `pyproject.toml` has `dependencies = []`. The build needs `setuptools>=61`; the `dev` extras are `pytest` and `ruff`, both unpinned (acceptable for dev).
   - `test_install.py` passed and confirmed that no runtime dependencies are installed.
   - `pip-audit` was not run (not installed). `npm` does not apply.
   - `examples/sample_app/app.py` imports `flask`, but it is only parsed, never imported.

## Notes on `.claude/` (product impact only)

No `.claude/` file affects the shipped package or its tests.
