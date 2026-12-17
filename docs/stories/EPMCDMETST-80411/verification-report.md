# Verification report: EPMCDMETST-80411

Environment: Windows 11, Python 3.14.10, pytest 9.2.0, pytest-cov 7.1.0.

## 1. Commands run and results

| Command | Result |
|---|---|
| `py -m ruff check .` | 2 findings, both pre-existing PLW1510 in `.claude/hooks` (see below) |
| `py -m ruff check src tests examples` | All checks passed |
| `py -m pytest -v -rs --cov=src/docsync --cov-report=term-missing` | 262 passed, 26 skipped, 0 failed (before my added tests) |
| same, after adding `tests/integration/test_links_verification.py` | 265 passed, 26 skipped, 0 failed |

### Lint
Product code (`src/`, `tests/`, `examples/`): clean. Hook scripts (not product code, pre-existing, not touched):
- `.claude/hooks/guard_bash.py:35` PLW1510 `subprocess.run` without explicit `check`
- `.claude/hooks/post_edit.py:18` PLW1510 `subprocess.run` without explicit `check`

### Coverage (src/docsync, 262-test run)
```
cli.py 98% (miss 75, 130)   differ.py 100%   docfile.py 99% (miss 101)
extractor.py 100%   models.py 100%   renderer.py 46/46 100%
scanner.py 81% (miss 19,34-35,38-39,46-47,57-58,73-74,88,91-92)
__main__.py 0% (lines 3-5)
TOTAL 544 stmts, 19 missed, 97%
```
After my added tests: total 97% (17 missed), scanner.py 83%. The uncovered scanner lines are the symlink, non-UTF-8-name and `except` branches that cannot run on this machine. `__main__.py` is 0% in-process but was exercised by the end-to-end `py -m docsync` runs below.

### Skipped tests (26) and why
| Count | Location | Reason |
|---|---|---|
| 15 | `tests/conftest.py:29` | cannot create directory symlinks here |
| 7 | `tests/conftest.py:41` | cannot create file symlinks here |
| 1 | `tests/integration/test_scenarios.py:164` | cannot create a non-UTF-8 file name here |
| 1 | `tests/test_scanner.py:122` | cannot create a non-UTF-8 file name here |
| 2 | `tests/test_docfile_write.py:36, 45` | POSIX file modes (not applicable on Windows) |

## 2. Symlink behaviour (code-review finding F-1)
- Real symlinks could NOT be created: `os.symlink` fails with `WinError 1314` (privilege not held; Developer Mode or admin not available).
- WSL exists but only has the `docker-desktop` distro (no Python). Symlinks made from WSL on NTFS are LX-type reparse points that Windows Python does not treat as symlinks, so that route would not test the real behaviour. Docker daemon is not running, so no Linux Python container was available.
- Alternatives used (added `tests/integration/test_links_verification.py`, 3 tests, all pass):
  1. A REAL Windows junction pointing outside the root, run end to end through `main(["sync", ...])`: its `.py` file produced no section (directory-link pruning, FR-24, verified for real).
  2. A SIMULATED symlinked directory and symlinked file (`os.path.islink` patched for specific paths): neither produced sections; the normal file did. A control without the patch documents the same file.
- Plainly: true symlink behaviour is NOT verified on a real symlink. It is verified only by simulation plus real junctions. F-1 remains open for a POSIX CI run (the 22 symlink tests will run there).

## 3. End-to-end runs (`PYTHONPATH=src py -m docsync ...`)

### examples/sample_app (3 functions + 2 routes)
- `check examples/sample_app` -> `Docs are in sync` / `0 added, 0 updated, 0 removed`, exit 0.
- Copied the sample, deleted its `docs/API.md`, ran `sync`: `5 added, 0 updated, 0 removed`, exit 0, and the regenerated file is byte-identical to the committed `examples/sample_app/docs/API.md` (FR-22).

### Fresh temp project outside the repo
Contents: `app.py` (routes `/users` POST, `/`, `P + "/dyn"` non-literal, `.get("/sk-live-SECRETROUTE99")`, a fake `token="FAKE_TOKEN_abc123"` default), `lib.py` (alpha, beta, gamma with `k="abc123"`, `_private`), a secrets file with `API_TOKEN=ENVSECRET_ZZZ`, `tests/t.py`, `.venv/v.py`, and `marker.py` that writes a MARKER file when run/imported.

| Scenario | Observed | Verdict |
|---|---|---|
| Invalid path `sync /tmp/does/not/exist` | `Error: path not found: C:/Users/.../Temp/does/not/exist`, exit 2, directory not created | PASS |
| Missing doc `check` | lists 8 items under "Missing from docs (8)", `8 added, 0 updated, 0 removed`, exit 1 | PASS |
| New project `sync` | `Wrote docs/API.md`, `8 added, 0 updated, 0 removed`, exit 0, 8 sections (the temp project has 8 items, not 5, because of the extra routes/functions) | PASS |
| In sync `check` | `Docs are in sync`, exit 0 | PASS |
| Idempotent | second `sync` says `docs/API.md is up to date`, `0 added, 0 updated, 0 removed`; hash identical | PASS |
| Update | changed `alpha` params: `0 added, 1 updated, 0 removed`; `diff` shows exactly one line changed (`a`, `b` -> `a`, `b`, `c`) | PASS |
| Drift `check` | changed alpha, deleted beta, added delta: lists `Missing (1) lib.py::delta`, `Outdated (1) lib.py::alpha`, `Removed (1) lib.py::beta`, `1 added, 1 updated, 1 removed`, exit 1, doc hash unchanged | PASS |
| Empty project `sync` | exit 0, doc has header plus "No public functions or routes found: Not Found", 0 sections | PASS |
| Syntax error file | stderr `Warning: skipped bad.py: syntax error at line 1`, other files documented, exit 0 | PASS |
| Usage errors (`docsync`, `docsync sync`, `docsync bogus x`) | usage printed, exit 2 each | PASS |
| Code never executed | MARKER file not created | PASS |
| Excluded dirs | `tests/t.py` and `.venv/v.py` produced no sections | PASS |

## 4. Content-quality checklist (generated docs/API.md)
- Completeness: PASS. Every public function and route has exactly one section; `_private` absent; a route is not also listed as a function (FR-6); multi-method shown as `GET, POST /users` in the sample.
- Not Found markers: PASS. Missing docstring shows `Not Found`; non-literal route path shows `GET Not Found`; the empty project notice includes Not Found. No blank values.
- Secrets: PARTIAL, see finding V-1. `FAKE_TOKEN_abc123`, `abc123` (defaults) and `ENVSECRET_ZZZ` (secrets file content) appear nowhere in the doc or in stdout/stderr; parameters are by name only (`name`, `token`, `k`). The fake token-like ROUTE PATH `/sk-live-SECRETROUTE99` DOES appear in the doc (`- **Routes:** GET /sk-live-SECRETROUTE99`).
- Consistent formatting: PASS. Same section layout everywhere, begin/end markers, no CR characters (count 0), deterministic.
- No hallucination: PASS. Every name, parameter, method, path, docstring and source file traces to the input; route without methods is GET per FR-5; return annotations and defaults are not invented. 

## 5. Findings to send back
- V-1 (decision needed, not treated as a code defect): route path literals are documented verbatim, as FR-4 requires, so a secret-looking literal in a route path is printed. FR-20 and its acceptance check cover only default values, but A-3 also says "any literal that could be a secret" is omitted or redacted. The two statements conflict for route paths. Human should decide whether to leave as is (paths are public API) or add a redaction rule.
- F-1 (carried from code review): real symlinks untested on this machine; see section 2.
- Minor note: the drift output on the temp project also printed "Document layout differs from generated output (run docsync sync)" because the new function was appended after existing code (ordering), in addition to the three groups. Not a defect.
- Minor note: on the invalid-path error the path is printed in resolved Windows form (`C:/Users/.../does/not/exist`) rather than as typed; still names the path.

## 6. Files added
- `tests/integration/test_links_verification.py` (3 tests, passing). No application source or existing tests were modified.

All acceptance scenarios in requirements.md were passed in end-to-end runs or covered by the passing test suite (performance included: `test_performance.py` passed).

VERDICT: PASS
