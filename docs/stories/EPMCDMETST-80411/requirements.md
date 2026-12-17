# Requirements: Documentation generated and kept in sync with code (EPMCDMETST-80411)

## 1. Overview
Developers update API documentation by hand, so it drifts from the code. This story delivers a local, from-scratch Python CLI tool (`docsync`) that scans a project folder for Python files, extracts public functions and Flask routes, and generates `docs/API.md` with one section per item. A `sync` command regenerates the doc so it matches the code. A `check` command compares code and doc, lists what is missing, outdated or removed, and exits non-zero on drift. Each run prints a short summary such as "3 added, 1 updated, 0 removed".

Source: https://jiraeu.epam.com/browse/EPMCDMETST-80411 (local copy: `input/EPMCDMETST-80411.md`). Type Story, 3 points, priority Low.

## 2. Functional Requirements
| ID | Requirement | Priority | Acceptance check |
|----|-------------|----------|------------------|
| FR-1 | The system shall provide a CLI `docsync` with two subcommands, `sync <path>` and `check <path>`, where `<path>` is the project folder. | Must | Given the tool is installed, when `docsync sync <path>` or `docsync check <path>` is run, then the command is accepted; any other subcommand or a missing `<path>` prints usage and exits 2 (A-1). |
| FR-2 | The system shall recursively scan the given project folder for `.py` files, applying the default exclusions (A-5), and read no other file types. | Must | Given a project with `.py`, `.txt` and `.env` files, when run, then only `.py` files are opened. |
| FR-3 | The system shall extract every public function (name not starting with `_`) defined at module level, with its name, parameters and docstring. | Must | Given a module with `def a(x, y=1)` and `def _b()`, then `a` is extracted with parameters `x, y=1` and `_b` is not. |
| FR-4 | The system shall extract every Flask route (function decorated with `@<obj>.route(...)`, or the shortcut decorators `.get/.post/.put/.delete/.patch`) with its name, parameters, docstring, HTTP method(s) and path. | Must | Given `@app.route("/users", methods=["POST"])` on `create_user`, then the item records method POST, path `/users`, name `create_user`. |
| FR-5 | When a route declares no `methods`, the system shall report the method as GET (Flask default) (A-8). | Must | Given `@app.route("/")` with no methods, then the method shown is GET. |
| FR-6 | The system shall treat a function that is a Flask route as a route item only (not also as a plain function), so each item has exactly one section. | Must | Given 3 plain functions and 2 routes, then exactly 5 sections exist. |
| FR-7 | The system shall use the literal text **Not Found** for any value that is missing or cannot be determined statically (for example no docstring, or a route path that is not a string literal). | Must | Given a function without a docstring, then its section shows `Not Found` for the docstring; the value is never blank or invented. |
| FR-8 | The system shall generate `docs/API.md` under the given project path, with a single section per function or route, in stable sorted order (by file path, then by line order within the file, with a documented tie-break) (A-6). | Must | Given the 3 functions + 2 routes project, when `docsync sync <path>` runs, then `<path>/docs/API.md` is created and contains 5 sections. |
| FR-9 | `sync` shall create the `docs/` directory if it does not exist. | Must | Given no `docs/` folder, when `sync` runs, then `docs/API.md` is created. |
| FR-10 | `sync` shall regenerate the document so that it matches the code, and shall change only the sections whose content differs from the code (new sections added, changed sections updated, sections of removed items deleted). | Must | Given an existing `docs/API.md` and one function whose parameters changed, when `sync` runs, then only that section's text differs and the summary reports "1 updated". |
| FR-11 | `sync` and `check` shall classify each item as added (in code, not in doc), updated (in both, content differs) or removed (in doc, not in code), and unchanged otherwise. | Must | Given a doc with one stale, one missing and one obsolete section, then the counts are 1 updated, 1 added, 1 removed. |
| FR-12 | `check` shall compare the code with the existing `docs/API.md` without modifying any file, and when differences exist, list each missing (added), outdated (updated) and removed item by name and location, then exit 1. | Must | Given an out-of-date doc, when `docsync check <path>` runs, then the three groups are listed, the file is unchanged, and the exit code is 1. |
| FR-13 | When the doc matches the code, `check` shall print "Docs are in sync" and exit 0. | Must | Given a matching doc, when `check` runs, then output contains "Docs are in sync" and exit code is 0. |
| FR-14 | When `docs/API.md` does not exist, `check` shall treat all code items as missing, list them, and exit 1. | Must | Given no doc and 5 items, then 5 items are listed as missing and exit code is 1. |
| FR-15 | After each run the system shall print a short summary in the form "N added, N updated, N removed" (for example "3 added, 1 updated, 0 removed"). | Must | Given the update scenario, output includes "0 added, 1 updated, 0 removed". |
| FR-16 | When the path does not exist or is not a directory, the system shall print a clear error message (stating the path and the reason) and exit 2, without creating any file. | Must | Given `docsync sync /does/not/exist`, then a message such as "Error: path not found: /does/not/exist" is printed and exit code is 2. |
| FR-17 | When a `.py` file cannot be read or has a syntax error, the system shall skip it, print a warning naming the file and the reason, continue with the remaining files, and still produce output. | Must | Given one file with invalid syntax among valid files, then the valid files' items are documented and a warning names the bad file. |
| FR-18 | When the project contains no `.py` files or no public functions or routes, `sync` shall write `docs/API.md` with a header and a "Not Found" style empty notice (no items), report "0 added, 0 updated, 0 removed" (or the removed count if stale sections existed), and exit 0. | Should | Given an empty project folder, then `sync` exits 0 and the doc contains no item sections. |
| FR-19 | Parsing shall use `ast` only; the system shall never import or execute scanned code. | Must | Given a scanned module that writes a marker file at import time, then after a run the marker file does not exist. |
| FR-20 | Default argument values shall be omitted from or redacted in the generated doc, so that no secret literal in the code appears in `docs/API.md`. | Must | Given `def connect(token="abc123")`, then `abc123` does not appear in the doc; the parameter is shown by name only (A-3). |
| FR-21 | Generated output shall be deterministic and idempotent: running `sync` twice on unchanged code yields byte-identical output and the second run reports "0 added, 0 updated, 0 removed"; line endings are normalised to `\n`. | Must | Given two consecutive `sync` runs, then the file hashes are equal. |
| FR-22 | The repository shall include a small sample project under `examples/` and its `docs/API.md` generated by the tool itself. | Must | Given `docsync sync examples/<sample>`, then the committed `docs/API.md` equals the output (and `check` exits 0). |
| FR-23 | The repository shall include a README with usage examples for `sync` and `check`, including exit codes. | Must | README contains runnable examples for both commands. |
| FR-24 | The system shall not follow symlinks that resolve outside the project root. | Should | Given a symlink to a directory outside the root, then its files are not scanned. |

## 3. Non-Functional Requirements
- Security: Standard library only; scanned code is parsed, never imported or executed (FR-19). No secrets or default values in output or logs (FR-20). Never read `.env` or any non-`.py` file (FR-2). Symlinks escaping the project root are not followed (FR-24). The only file written is `<path>/docs/API.md`; the path is validated before use.
- Performance: Both `sync` and `check` complete in under 5 seconds for a project of about 100 Python files on a typical developer machine (A-10).
- Reliability: Missing path, unreadable file, syntax error, empty project and missing doc are handled with clear messages and defined exit codes (0 in sync/success, 1 drift found, 2 usage or path error). Missing data appears as **Not Found**. A failed write reports an error and exits non-zero without leaving a partial `docs/API.md` (A-11).
- Maintainability: Python 3.10+; unit tests with pytest covering every acceptance scenario and edge case; a readable, modular structure (scanner, extractor, renderer, differ, CLI); README with usage examples. No third-party runtime dependencies.
- Portability: Runs locally on Windows and POSIX; output is identical across platforms (normalised line endings and forward-slash paths in the doc).

## 4. Assumptions
- A-1: Exit codes: 0 = in sync / success, 1 = drift found (`check` only), 2 = usage or path error.
- A-2: Python standard library only (`argparse`, `ast`, `pathlib`, etc.); the tool is invoked as `docsync` (console script or `python -m docsync`).
- A-3: Default values and any literal that could be a secret are omitted or redacted; parameters are shown by name (and annotation if present), never with defaults.
- A-4: The tool never reads `.env` files or any file that is not `.py`.
- A-5: Default exclusions: `venv`, `.venv`, `__pycache__`, `.git`, `site-packages`, and `tests` directories (also `docs`, since it holds output only).
- A-6: Output order: sorted by relative file path (POSIX style), then by source line. Each section carries a heading with the item name and a source location (file path, no machine-specific absolute path).
- A-7: "Public function" means a module-level function (sync or async) whose name does not start with an underscore; methods and nested functions are not included; `__all__` is not considered.
- A-8: Flask route detection is syntactic (decorator attribute `route`, `get`, `post`, `put`, `delete`, `patch`); a route with no `methods` is documented as GET. Multiple methods are listed together. Multiple route decorators on one function are documented in one section listing every method/path pair.
- A-9: Section identity is the item key (relative file path + function name); a changed signature, docstring, method or path makes the item "updated"; a rename or move is reported as one removed and one added.
- A-10: The 5-second target applies to both `sync` and `check` for about 100 files.
- A-11: `sync` writes the file atomically (temp file then replace) so a failure does not corrupt an existing doc.
- A-12: Docstrings are included as-is (first full docstring text, normalised line endings); empty docstring is treated as **Not Found**.
- A-13: `docs/API.md` is written under the given project path; the doc is only ever overwritten by `sync`, never by `check`. Hand-edited content outside generated sections is not preserved (the file is fully tool-owned).
- A-14: Warnings go to stderr; summary, drift listing and "Docs are in sync" go to stdout.
- A-15: The sample project for the Definition of Done lives under `examples/`, containing 3 plain functions and 2 Flask routes. Flask itself need not be installed to scan it.
- A-16: Unreadable-file or syntax-error warnings do not change the exit code on their own.

## 5. Out of Scope
Other languages, a web UI, AI-written descriptions, Confluence publishing, scheduled runs. Also (by assumption): documenting classes and methods, non-Flask frameworks, Blueprint URL prefix resolution, and preserving hand-written content in `docs/API.md`.

## 6. Open Questions
- OQ-1: Should the `docs`/`tests` exclusions be configurable (flag or config file)? Assumed not in this story.
- OQ-2: Should Blueprint `url_prefix` be resolved into the route path? Assumed no; the decorator's own path is documented.
- OQ-3: Should a syntax-error file make `check` fail (exit 1) rather than only warn? Assumed warn only (A-16).
- OQ-4: The `<path>` placeholders were stripped in the Jira rendering; confirmed from context that `<path>` is the project folder argument.

## 7. Acceptance Criteria
```
Scenario: Generate docs for a new project
  Given a Python project with 3 public functions and 2 Flask routes and no docs/API.md
  When I run "docsync sync <path>"
  Then <path>/docs/API.md is created
  And it contains one section for each of the 5 items
  And the summary reports "5 added, 0 updated, 0 removed"
  And the exit code is 0

Scenario: Update docs after a code change
  Given docs/API.md exists and matches the code
  And one function's parameters were changed in the code
  When I run "docsync sync <path>"
  Then only that function's section is changed
  And the summary reports "0 added, 1 updated, 0 removed"

Scenario: Detect drift
  Given docs/API.md is out of date (one outdated, one missing, one removed item)
  When I run "docsync check <path>"
  Then the tool lists the outdated, missing and removed items
  And docs/API.md is not modified
  And the exit code is 1

Scenario: Docs already in sync
  Given docs/API.md matches the code
  When I run "docsync check <path>"
  Then the tool prints "Docs are in sync"
  And the exit code is 0

Scenario: Invalid path
  When I run "docsync sync /does/not/exist"
  Then the tool shows a clear error message naming the path
  And the exit code is 2
  And no file is created

Scenario: Missing doc on check
  Given a project with code items and no docs/API.md
  When I run "docsync check <path>"
  Then all items are listed as missing and the exit code is 1

Scenario: Empty project
  Given a project folder with no Python files
  When I run "docsync sync <path>"
  Then the tool exits 0, writes a doc with no item sections and does not crash

Scenario: Syntax error in one file
  Given one .py file has a syntax error and others are valid
  When I run "docsync sync <path>"
  Then the valid files are documented
  And a warning on stderr names the bad file
  And the exit code is 0

Scenario: Missing docstring or route path
  Given a function with no docstring and a route whose path is not a string literal
  When I run "docsync sync <path>"
  Then the generated section shows "Not Found" for the missing value

Scenario: No secrets in output
  Given a function with a default argument value "abc123" and a .env file containing a token
  When I run "docsync sync <path>"
  Then neither "abc123" nor the .env content appears in docs/API.md or console output
  And the .env file is never opened

Scenario: Code is never executed
  Given a scanned module that creates a file when imported
  When I run "docsync sync <path>"
  Then that file is not created

Scenario: Idempotent and deterministic output
  Given unchanged code
  When I run "docsync sync <path>" twice
  Then docs/API.md is byte-identical after both runs
  And the second summary reports "0 added, 0 updated, 0 removed"

Scenario: Performance
  Given a project of about 100 Python files
  When I run "docsync sync <path>" and "docsync check <path>"
  Then each completes in under 5 seconds

Scenario: Excluded directories and symlinks
  Given .venv, __pycache__, tests and a symlink pointing outside the root contain .py files
  When I run "docsync sync <path>"
  Then none of those files produce sections

Scenario: Definition of Done sample
  Given the sample project under examples/
  When I run "docsync sync examples/<sample>"
  Then the committed docs/API.md matches the output and "docsync check" exits 0
```
