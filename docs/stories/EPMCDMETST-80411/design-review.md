# Design Review: docsync (EPMCDMETST-80411)

Review round: 3 (second re-review, last allowed loop). Inputs: `requirements.md` (approved, unchanged by human decision), `architecture.md` v4, and this file's round-1 and round-2 findings DR-1..DR-27.
Reviewer stance: skeptical. v4 closes both round-2 Medium findings (DR-21 read confinement, DR-22 lone surrogates). It also closes DR-23, DR-24 and DR-27, and records DR-25 and DR-26 as risks R-16 and R-17, as the human decided. I checked the new material closely: `check_confined` (5.5), `scanner.is_link_or_junction` (5.6), surrogate escaping (5.4 rule 2 and the single-line check), and the per-file `except Exception` catch-all (5.3). I found no new High or Medium defect. The new findings DR-28..DR-31 are all Low. They are implementation or test details the planner can handle without changing the design.

## 1. Findings

Status legend: **Resolved** = closed by v3/v4 (section cited). **Accepted** = human accepted it as a documented risk, and the risk ID is confirmed present in architecture section 10. **Open** = new in round 3 (Low, for the planner).

### 1.1 Round-1 findings (DR-1..DR-20), all closed in round 2, re-confirmed against v4

| ID | Area | Severity | Description (condensed) | Resolution evidence (v4) | Status | Decision |
|----|------|----------|-------------------------|--------------------------|--------|----------|
| DR-1 | security | High | Raw `ast.unparse` of annotations leaked literals | 5.3 whitelist sanitiser with the `Annotated` slice rule (now made precise for DR-24), section 7, tests in section 9 | Resolved | Resolved |
| DR-2 | security | Med | `SyntaxWarning` echoed source lines | 2, 5.3: `catch_warnings` + `simplefilter("ignore")` | Resolved | Resolved |
| DR-3 | failure modes | Med | `RecursionError`/`MemoryError` aborted the run; `str(exc)` printed | 5.3 now uses a per-file `except Exception` (a superset). The top-level handler prints the type only (5.1, 8) | Resolved | Resolved |
| DR-4 | failure modes | Med | Unreadable directories skipped silently | `os.walk(onerror=...)`, 5.1 format, 8, R-9 | Resolved | Resolved |
| DR-5 | failure modes / req. coverage | Med | `check` and `sync` disagreed on "in sync" | 4 notes, 5.1, `layout_differs`, 9 | Resolved | Resolved |
| DR-6 | determinism | Med | `\r`, `splitlines()` and unsafe route values | 5.4 rules 1-3 and the single-line check, now including surrogates | Resolved | Resolved |
| DR-7 | determinism / testability | Med | Section-text contract under-specified | 5.4 byte contract and invariants | Resolved | Resolved |
| DR-8 | failure modes / portability | Med | Atomic write not Windows-safe | 5.5 steps 3-8 (residual R-17) | Resolved | Resolved |
| DR-9 | security | Med | Writes could escape through a linked `docs` | 5.5 `check_confined` before and after `mkdir` | Resolved | Resolved |
| DR-10 | security / portability | Med | Junctions not covered by `followlinks=False` | 5.6 helper used for pruning; per-file resolve-inside-root check | Resolved | Resolved |
| DR-11 | portability / testability | Med | `autocrlf` broke byte-equality tests | `.gitattributes`, 4 notes, R-14 | Resolved | Resolved |
| DR-12 | portability | Med | Non-ASCII crashed legacy consoles | `backslashreplace` reconfiguration (3.2, 8) | Resolved | Resolved |
| DR-13 | requirement coverage | Med | FR-3 `x, y=1` vs OQ-5 `x, y` | Authority note; architecture governs (agreed decision 13) | Resolved | Resolved |
| DR-14 | scalability / security | Low | `.env/`/`env/` venv scanned | R-10, OQ-6 | Accepted | Accepted (R-10, OQ-6) |
| DR-15 | failure modes | Low | Odd file names, NFD/NFC keys | R-12. The v4 wording is now correct: non-UTF-8 names are skipped (DR-22) | Accepted | Accepted (R-12) |
| DR-16 | failure modes | Low | Decode errors on the existing doc | R-15 | Accepted | Accepted (R-15) |
| DR-17 | requirement coverage | Low | Subparsers not required on 3.10; empty path | R-13 (planner instructions) | Accepted | Accepted (R-13) |
| DR-18 | testability | Low | Windows/CI test limits | R-11 | Accepted | Accepted (R-11) |
| DR-19 | dependencies | Low | Grammar differences across Python versions | R-7 | Accepted | Accepted (R-7) |
| DR-20 | security | Low | Route paths can carry secrets | R-3 | Accepted | Accepted (R-3) |

### 1.2 Round-2 findings (DR-21..DR-27)

| ID | Area | Severity | Description (condensed) | Resolution evidence (v4) | Status | Decision |
|----|------|----------|-------------------------|--------------------------|--------|----------|
| DR-21 | security | Med | Confinement covered writes but not reads. `check` and unchanged `sync` read through a linked `docs`/`API.md`, and a linked `API.md` was silently replaced | `docfile.check_confined(root)` (5.2, 5.5) is called by the CLI in **both** commands right after path validation and before `read_existing` (3.2 "Must not", 4 sequence and notes). It refuses a linked or junction `docs`, a `docs` whose realpath is not `realpath(root)/docs`, and a linked or junction `API.md`. It is reused in `write_atomic` before and after `mkdir`. The 5.1 row, section 7, the section 8 row and the section 9 NFR Security row are all updated. The tests cover `check`, unchanged `sync` and a linked `API.md`, with the target never opened. I traced the absent-`docs`, regular-dir and broken-junction cases on 3.10 and 3.12: a broken `docs` junction is still refused by the realpath comparison even when the 3.10 fallback returns False. Residual: a TOCTOU race (R-18) and hard links (DR-30). | Resolved | Resolved |
| DR-22 | failure modes | Med | A lone surrogate made `document.encode("utf-8")` fail, so `sync` failed permanently | 5.4 rule 2 escapes U+D800-U+DFFF as `\udXXX` and states the invariant "every rendered string is encodable as strict UTF-8". The single-line check renders route paths and methods that contain a surrogate as `Not Found`. The scanner skips files whose relative path is not valid UTF-8 and prints a warning through the `backslashreplace` stream. That handler does encode lone surrogates, so the warning itself cannot crash. 5.1, 8, 9, R-12 and the tests are updated. Function names and sanitised annotations cannot carry surrogates (identifiers only, no string constants). Keys from the existing doc are decoded strictly. So no other unencodable path to stdout or the doc remains. | Resolved | Resolved |
| DR-23 | security | Low | `config.py -> .env` made the extractor open `.env` | The scanner skips every file for which `os.path.islink` is true (2, 3.2, 5.6, 7, 8, 9), and a test is listed. Residual: hard links (DR-30). | Resolved | Resolved |
| DR-24 | failure modes | Low | `Annotated` edge cases and exception types outside the catch list aborted the run; `line None` | (a) 5.3 defines the slice rule: a non-empty Tuple gives `elts[0]`, an empty Tuple gives `...`, otherwise the slice itself. It also adds a per-file `except SyntaxError` and then `except Exception` around parsing and Item building, with a type-only warning. `BaseException` is not caught. (b) `syntax error` with no suffix when `lineno` is `None` (5.1, 8). (c) The cosmetic `....bar` rendering is deliberately unchanged. It was optional and I accept it. Tests are listed. Note on the catch-all: see DR-29. | Resolved | Resolved |
| DR-25 | determinism / FR-11 | Low | Rendering collisions hide some real changes | Recorded as R-16. It includes the planner note to render the no-parameter marker as plain `none` with no backticks. | Accepted | Accepted (R-16) |
| DR-26 | failure modes | Low | Read-only `API.md` on Windows: cleanup masks the error and leaves the temp file | Recorded as R-17. The DR-8 "no temp file" test must force failure without a read-only doc. | Accepted | Accepted (R-17) |
| DR-27 | testability / portability | Low | Junction detection in the scanner was not specified for 3.10/3.11 and had no test | 5.6 adds `scanner.is_link_or_junction`, shared by pruning and `check_confined`: `islink`, then `os.path.isjunction` on 3.12+, else a `realpath` comparison for directories. I checked it. A plain directory compares equal on POSIX and Windows (normcase on both sides). A junction compares unequal. 8.3 short names or volume mount points give at most a false positive, which is fail-safe as 5.6 states. The section 9 tests cover in-root and outside-root junctions, a junction `docs`, the fallback with `isjunction` removed, and a POSIX symlinked directory. | Resolved | Resolved |

### 1.3 Architect-added risk R-18 (judged)

| Risk | Assessment | Status | Decision |
|------|------------|--------|----------|
| R-18: TOCTOU between `check_confined` and the subsequent read, `mkstemp` or `os.replace` | I agree with accepting it. Static links, the realistic case (for example a malicious checkout in CI), are now refused before any read. Exploiting the race needs a concurrent local process that can already write to the project folder, and that is outside the threat model of a single-user local CLI. Closing the race fully would need `O_NOFOLLOW`/`openat`-style handling on every path component. That is not portable to Windows and is out of proportion for a 3-point story. Suggestion (not required): widen R-18's wording to cover hard links (DR-30). | Accepted | Accepted (R-18) |

### 1.4 New findings (introduced by or visible in v4)

| ID | Area | Severity | Description | Recommendation | Status | Decision |
|----|------|----------|-------------|----------------|--------|----------|
| DR-28 | failure modes / portability | Low | **`docs` as a regular file gives different `check` results on Windows and POSIX.** `check_confined` passes when `docs` is a regular file: it is not a link, its realpath equals `realpath(root)/docs`, and `lexists(docs/API.md)` is false. `read_existing` is specified as "None if absent; raises OSError" (5.2). Opening `docs/API.md` under a file raises `NotADirectoryError` on POSIX (`cannot read`, exit 2), but `FileNotFoundError` on Windows (likely treated as absent: `docs/API.md not found`, exit 1). The section 8 row "`docs` exists as a file" covers only the write path. This conflicts with the NFR Portability goal of identical behaviour. | Planner: in `read_existing`, if `docs` exists and is not a directory, raise `OSError` explicitly so that both platforms give `Error: cannot read <path>/docs/API.md: not a directory` and exit 2 for `check`. Add one test. No architecture change needed. | Open | Proposed |
| DR-29 | testability | Low | **The per-file `except Exception` catch-all (5.3) can hide extractor bugs in tests.** It is the right runtime behaviour (FR-17). However, a regression such as an `AttributeError` in parameter rendering would turn into a skipped file plus a stderr warning. A test that only asserts the exit code or a subset of sections could then still pass. | Planner: tests over valid fixtures (including `examples/sample_app` and the FR-21/FR-22 tests) must assert that stderr is empty. The DR-24 test that forces an `AttributeError` must also assert that the other files' sections are present. Keep the catch-all scope to parsing and Item building only, as specified, not to rendering or I/O. | Open | Proposed |
| DR-30 | security | Low | **Hard links are not detected by any of the link checks.** `os.path.islink`, `isjunction` and the realpath comparison all treat a hard link as a regular file. So (a) `config.py` hard-linked to `.env` is opened by the extractor. Its content is not rendered, but this is the FR-2/A-4 "never opened" case that DR-23 closed for symlinks. (b) `docs/API.md` hard-linked to a file outside the root is read by `check`. `sync`'s `os.replace` only breaks the link and never modifies the target, so the write path is safe. Creating these needs write access to the project folder, and NTFS allows hard links without admin rights on the same volume. | Accept as a documented risk: extend R-18 (or R-4) with "hard links are indistinguishable from regular files and are not detected". Optional and cheap: in the scanner, skip `.py` files with `st_nlink > 1`, with a warning. Do not apply that check to `API.md`, because the write path is already safe. | Open | Proposed |
| DR-31 | testability / implementation | Low | **Two small spec-to-code pitfalls.** (a) `DocsLinkError` is a subclass of `OSError` (5.2), and `write_atomic` can raise both. If the CLI's `except OSError` comes first, a refusal is printed as `cannot write ...` instead of `refusing to follow link ...` (5.1). (b) The DR-22 test for a non-UTF-8 file name is stated as "On POSIX". macOS APFS rejects non-UTF-8 names, so creating the file fails there. On Windows a lone-surrogate name can be created through Python, so the case can also be tested there. | (a) Planner: catch `DocsLinkError` before `OSError` in `cli.py`, and add a test asserting the exact refusal text for `sync` with changes. (b) Planner: create the file in a `try`, `pytest.skip` on `OSError`/`UnicodeEncodeError` (R-11 technique), and run the test on every OS where creation succeeds. | Open | Proposed |

## 2. Requirement Coverage Gaps

I re-checked every FR and NFR against architecture section 9 and the v4 mechanisms. Every round-1 and round-2 gap is closed or accepted. Remaining minor gaps, none blocking:

| Req | Gap | Finding |
|-----|-----|---------|
| NFR Portability, FR-14 | `check` with `docs` as a regular file exits 1 on Windows and 2 on POSIX unless `read_existing` handles it explicitly | DR-28 (Low, planner) |
| FR-2 / A-4, NFR Security | Hard-linked `.py` -> `.env` and hard-linked `API.md` are not detected | DR-30 (Low, accept or cheap `st_nlink` skip) |
| NFR Maintainability (tests cover every scenario) | The catch-all could hide extractor regressions unless tests assert empty stderr | DR-29 (Low, planner) |
| FR-10 / FR-11 | Contrived rendering collisions | DR-25 (Accepted, R-16) |
| NFR Reliability (A-11) | Read-only doc on Windows leaves a temp file | DR-26 (Accepted, R-17) |
| FR-1, FR-16, FR-2 (`.env/` venv) | Planner instructions recorded | DR-17, DR-14 (Accepted, R-13, R-10) |

Adequately covered: FR-1 (with R-13), FR-2 (apart from hard links, DR-30), FR-3 (by DR-13 authority), FR-4 to FR-24, NFR Security, NFR Performance (the 3.10/3.11 fallback adds one `realpath` per directory, which is negligible at about 100 files), NFR Reliability, NFR Maintainability, NFR Portability (apart from DR-28).

## 3. Agreed Design Decisions

Carried over from rounds 1 and 2 (still endorsed):

1. Analysis uses `ast.parse` on bytes only, with no import or execution (FR-19), and honours PEP 263 cookies.
2. The tool owns the whole file (A-13). Sections are delimited by whole-line HTML comment markers keyed by `rel_path::name`.
3. Drift classification is an exact string comparison of deterministically rendered sections, with no line numbers.
4. Docstrings are rendered as a 4-space indented block, split only on `\n`.
5. `sync` skips the write when the output is byte-identical. This happens only after `check_confined` has passed (DR-21).
6. The walk prunes in place and never follows directory symlinks or junctions (R-4).
7. OQ-1: `EXCLUDED_DIRS` is fixed and not configurable.
8. OQ-5: parameters are shown by name plus sanitised annotation, with no defaults.
9. OQ-2: Blueprint `url_prefix` is not resolved. OQ-3: a syntax error only warns (A-16), still to be confirmed with the PO.
10. Ordering is `(rel_path POSIX, lineno, name)`.
11. Duplicate definitions: the last one wins, with a warning.
12. Standard library only. setuptools is used at build time and pytest only for development.
13. DR-13: `requirements.md` stays unchanged, and `architecture.md` governs FR-3 (`def a(x, y=1)` gives `x, y`).
14. DR-1: whitelist annotation sanitiser. Forward references are lost (R-8).
15. DR-5/DR-11: two in-sync predicates. CRLF-only drift passes `check` and is rewritten once by `sync`.
16. DR-6/DR-7: the 5.4 byte contract and its invariants.
17. DR-8/DR-9: the confined atomic write recipe in 5.5.
18. DR-14..DR-20: accepted as risks R-10/OQ-6, R-12, R-15, R-13, R-11, R-7 and R-3.

New in round 3:

19. **DR-21:** `check_confined` runs in both commands before any read of `docs/API.md`, and again before and after `mkdir` in `write_atomic`. A linked `docs` or a linked `API.md` always exits 2 with `refusing to follow link: <offending path>`.
20. **DR-22:** lone surrogates are escaped in docstrings (`\udXXX`), make single-line values `Not Found`, and cause files with non-UTF-8 names to be skipped with a warning. Every rendered document encodes as strict UTF-8.
21. **DR-23:** symlinked files are skipped outright rather than resolved and re-checked.
22. **DR-24:** per-file `except SyntaxError` then `except Exception` around parsing and Item building, with type-only warnings. `Annotated` slice rule as in 5.3.
23. **DR-27:** one shared `scanner.is_link_or_junction` (5.6) for pruning and confinement. It works on 3.10+, and a false positive is fail-safe.
24. **DR-25, DR-26, R-18 (human decision / reviewer concurrence):** accepted as risks R-16, R-17 and R-18. The planner should render the no-parameter marker as plain `none` (no backticks), following R-16's note.

## 4. Notes on the specifically requested areas

- **`check_confined` (5.5).** Correct and called in the right place (section 4, before `read_existing`, in both commands). The `lexists` early return for an absent `docs` is safe, because `write_atomic` re-checks after `mkdir`. The realpath comparison catches a broken `docs` junction on 3.10/3.11 even though `is_link_or_junction` returns False for it (`isdir` is false). For a broken `API.md` junction on 3.10/3.11 the helper returns False, but the subsequent open fails with `cannot read`, so nothing outside the root is read. Remaining gaps: `docs` as a regular file (DR-28), hard links (DR-30), and the race (R-18, accepted).
- **`scanner.is_link_or_junction` (5.6).** Sound. `islink` catches symlinked files and directories on all versions. `isjunction` is used on 3.12+. The fallback compares `normcase(realpath(path))` with `normcase(realpath(parent) + name)`, which cannot fire for a plain directory and always fires for a junction to another location. All error directions are fail-safe. Exercising the fallback by deleting `os.path.isjunction` in tests is a good way to cover 3.10/3.11 behaviour on a 3.12 CI runner.
- **Surrogate escaping (5.4).** Complete. Surrogates are the only code points that strict UTF-8 cannot encode, and every source of them (docstring literals, route and method literals, file system names) is now handled. Function names, sanitised annotations and existing-doc keys cannot contain them. Escaped surrogates collide with the literal text `\ud800` in a docstring, which is the same class as R-16 (b) and is accepted.
- **Per-file catch-all (5.3).** Correct scope: parsing and Item building only, with `BaseException` excluded, so Ctrl+C still works. `IndentationError`/`TabError` go to the `SyntaxError` handler. No message text reaches stderr. Testing caveat: DR-29.

## 5. Verdict

v4 resolves every change request from rounds 1 and 2. DR-21 and DR-22, the two Medium blockers from round 2, are closed with sound and testable mechanisms. DR-23, DR-24 and DR-27 are closed. DR-25 and DR-26 are confirmed in section 10 as R-16 and R-17, and I concur with accepting the architect's R-18 (TOCTOU). The new findings DR-28..DR-31 are all Low. They do not require changes to `architecture.md` and can be handled by the planner in `impl-plan.md`. For DR-30, the human may prefer to add one sentence to R-18 at a later revision, but that is not a precondition for planning.

VERDICT: APPROVED
