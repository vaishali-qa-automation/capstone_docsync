"""Command line interface: argparse, path validation, orchestration (architecture 3.2, 5.1)."""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

from docsync import docfile
from docsync.differ import diff
from docsync.extractor import extract_items
from docsync.models import DiffResult
from docsync.renderer import render_document, render_sections
from docsync.scanner import find_python_files

EXIT_OK = 0
EXIT_DIFF = 1
EXIT_ERROR = 2


class CliError(Exception):
    """A reportable failure: the message is printed to stderr and the exit code is 2."""


@dataclass(frozen=True)
class Analysis:
    """Everything both commands need after scanning, rendering and reading the doc."""

    document: str
    raw: bytes | None
    result: DiffResult


def _configure_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(errors="backslashreplace")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="docsync",
        description="Generate and check docs/API.md for public functions and Flask routes.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (
        ("sync", "write or update <path>/docs/API.md"),
        ("check", "report differences between the code and <path>/docs/API.md"),
    ):
        sub = subparsers.add_parser(name, help=help_text)
        sub.add_argument("path", help="project folder")
    return parser


def _validate_root(raw_path: str) -> Path:
    if not raw_path.strip():
        raise CliError(f"Error: path not found: {raw_path}")
    root = Path(raw_path)
    if not root.exists():
        raise CliError(f"Error: path not found: {raw_path}")
    if not root.is_dir():
        raise CliError(f"Error: not a directory: {raw_path}")
    return root


def _read_doc(root: Path) -> tuple[bytes | None, str | None]:
    """Read the existing doc as (raw bytes, normalised text); both None when absent."""
    api = docfile.doc_path(root)
    try:
        raw = docfile.read_existing(root)
        text = docfile.normalise(raw) if raw is not None else None
    except docfile.DocsLinkError:
        raise
    except UnicodeDecodeError:
        raise CliError(f"Error: cannot read {api}: not valid UTF-8") from None
    except OSError as exc:
        raise CliError(f"Error: cannot read {api}: {exc.strerror or exc}") from None
    return raw, text


def _analyse(root: Path) -> Analysis:
    docfile.check_confined(root)
    files, warnings = find_python_files(root)
    items, extract_warnings = extract_items(root, files)
    warnings = warnings + extract_warnings
    expected = render_sections(items)
    document = render_document(items)
    raw, text = _read_doc(root)
    existing, parse_warnings = docfile.parse_sections(text) if text is not None else ({}, [])
    for warning in warnings + parse_warnings:
        print(warning, file=sys.stderr)
    return Analysis(document, raw, diff(expected, existing, document, text))


def _summary(result: DiffResult) -> str:
    return f"{len(result.added)} added, {len(result.updated)} updated, {len(result.removed)} removed"


def _print_group(title: str, keys: tuple[str, ...]) -> None:
    if keys:
        print(f"{title} ({len(keys)}):")
        for key in keys:
            print(f"  - {key}")


def run_check(root: Path) -> int:
    analysis = _analyse(root)
    result = analysis.result
    if result.in_sync:
        print("Docs are in sync")
        print(_summary(result))
        return EXIT_OK
    if analysis.raw is None:
        print("docs/API.md not found")
    _print_group("Missing from docs", result.added)
    _print_group("Outdated in docs", result.updated)
    _print_group("Removed from code", result.removed)
    if analysis.raw is not None and result.layout_differs:
        print("Document layout differs from generated output (run docsync sync)")
    print(_summary(result))
    return EXIT_DIFF


def _write_doc(root: Path, document: str) -> None:
    try:
        docfile.write_atomic(root, document)
    except docfile.DocsLinkError:
        raise
    except OSError as exc:
        api = docfile.doc_path(root)
        raise CliError(f"Error: cannot write {api}: {exc.strerror or exc}") from None


def run_sync(root: Path) -> int:
    analysis = _analyse(root)
    if analysis.raw != analysis.document.encode("utf-8"):
        _write_doc(root, analysis.document)
        print("Wrote docs/API.md")
    else:
        print("docs/API.md is up to date")
    print(_summary(analysis.result))
    return EXIT_OK


COMMANDS = {"sync": run_sync, "check": run_check}


def _dispatch(args: argparse.Namespace) -> int:
    root = _validate_root(args.path)
    return COMMANDS[args.command](root)


def _parse(argv: list[str] | None) -> argparse.Namespace | int:
    try:
        return _build_parser().parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else EXIT_ERROR


def main(argv: list[str] | None = None) -> int:
    _configure_streams()
    try:
        args = _parse(argv)
        if isinstance(args, int):
            return args
        return _dispatch(args)
    except docfile.DocsLinkError as exc:
        print(f"Error: refusing to follow link: {exc.path}", file=sys.stderr)
    except CliError as exc:
        print(str(exc), file=sys.stderr)
    except Exception as exc:  # noqa: BLE001 - last-resort handler, prints the type only
        print(f"Error: unexpected failure ({type(exc).__name__})", file=sys.stderr)
    return EXIT_ERROR
