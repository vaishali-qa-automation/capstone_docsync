"""Static extraction of public functions and Flask routes (never imports or executes code)."""

from __future__ import annotations

import ast
import warnings
from pathlib import Path

from docsync.models import NOT_FOUND, Item, Route, single_line_value

ROUTE_ATTRS = frozenset({"route", "get", "post", "put", "delete", "patch"})

def _ellipsis() -> ast.expr:
    return ast.Constant(value=...)


# ---------------------------------------------------------------- annotation sanitiser


def _is_annotated(value: ast.expr) -> bool:
    if isinstance(value, ast.Name):
        return value.id == "Annotated"
    return isinstance(value, ast.Attribute) and value.attr == "Annotated"


def _annotated_inner(slice_node: ast.expr) -> ast.expr:
    """Pick T from Annotated[T, ...] (DR-24 slice rule)."""
    if isinstance(slice_node, ast.Tuple):
        return slice_node.elts[0] if slice_node.elts else _ellipsis()
    return slice_node


def sanitize_annotation(node: ast.expr) -> ast.expr:
    """Rebuild an annotation from a whitelist so no literal or call can reach the output."""
    if isinstance(node, ast.Name):
        return ast.Name(id=node.id, ctx=ast.Load())
    if isinstance(node, ast.Attribute):
        return ast.Attribute(value=sanitize_annotation(node.value), attr=node.attr, ctx=ast.Load())
    if isinstance(node, ast.Subscript):
        if _is_annotated(node.value):
            return sanitize_annotation(_annotated_inner(node.slice))
        return ast.Subscript(
            value=sanitize_annotation(node.value),
            slice=sanitize_annotation(node.slice),
            ctx=ast.Load(),
        )
    if isinstance(node, ast.Tuple):
        return ast.Tuple(elts=[sanitize_annotation(e) for e in node.elts], ctx=ast.Load())
    if isinstance(node, ast.List):
        return ast.List(elts=[sanitize_annotation(e) for e in node.elts], ctx=ast.Load())
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        return ast.BinOp(
            left=sanitize_annotation(node.left),
            op=ast.BitOr(),
            right=sanitize_annotation(node.right),
        )
    if isinstance(node, ast.Constant) and (node.value is None or node.value is Ellipsis):
        return ast.Constant(value=node.value)
    return _ellipsis()


def _render_annotation(node: ast.expr) -> str:
    return ast.unparse(sanitize_annotation(node))


# ---------------------------------------------------------------- parameters


def _param(arg: ast.arg, prefix: str = "") -> str:
    text = prefix + arg.arg
    if arg.annotation is not None:
        text += ": " + _render_annotation(arg.annotation)
    return text


def extract_params(args: ast.arguments) -> tuple[str, ...]:
    """Parameters in signature order by name plus sanitised annotation; defaults never read."""
    params = [_param(a) for a in args.posonlyargs]
    if args.posonlyargs:
        params.append("/")
    params.extend(_param(a) for a in args.args)
    if args.vararg is not None:
        params.append(_param(args.vararg, "*"))
    elif args.kwonlyargs:
        params.append("*")
    params.extend(_param(a) for a in args.kwonlyargs)
    if args.kwarg is not None:
        params.append(_param(args.kwarg, "**"))
    return tuple(params)


# ---------------------------------------------------------------- routes


def _string_constant(node: ast.expr | None) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _route_path(call: ast.Call) -> str:
    node: ast.expr | None = None
    if call.args and not isinstance(call.args[0], ast.Starred):
        node = call.args[0]
    else:
        node = next((k.value for k in call.keywords if k.arg == "rule"), None)
    value = _string_constant(node)
    return NOT_FOUND if value is None else single_line_value(value)


def _declared_methods(call: ast.Call) -> tuple[str, ...]:
    keyword = next((k for k in call.keywords if k.arg == "methods"), None)
    if keyword is None:
        return ("GET",)
    if not isinstance(keyword.value, (ast.List, ast.Tuple)) or not keyword.value.elts:
        return (NOT_FOUND,)
    methods: list[str] = []
    for element in keyword.value.elts:
        text = _string_constant(element)
        if text is None or not text.strip() or single_line_value(text) == NOT_FOUND:
            return (NOT_FOUND,)
        upper = text.upper()
        if upper not in methods:
            methods.append(upper)
    return tuple(methods)


def _route_from_decorator(decorator: ast.expr) -> Route | None:
    if not isinstance(decorator, ast.Call) or not isinstance(decorator.func, ast.Attribute):
        return None
    attr = decorator.func.attr
    if attr not in ROUTE_ATTRS:
        return None
    methods = _declared_methods(decorator) if attr == "route" else (attr.upper(),)
    return Route(methods=methods, path=_route_path(decorator))


def extract_routes(node: ast.FunctionDef | ast.AsyncFunctionDef) -> tuple[Route, ...]:
    routes = (_route_from_decorator(d) for d in node.decorator_list)
    return tuple(r for r in routes if r is not None)


# ---------------------------------------------------------------- items


def _docstring(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str | None:
    text = ast.get_docstring(node, clean=True)
    if text is None or not text.strip():
        return None
    return text


def build_item(rel_path: str, node: ast.FunctionDef | ast.AsyncFunctionDef) -> Item:
    return Item(
        rel_path=rel_path,
        name=node.name,
        lineno=node.lineno,
        is_async=isinstance(node, ast.AsyncFunctionDef),
        params=extract_params(node.args),
        docstring=_docstring(node),
        routes=extract_routes(node),
    )


def extract_file_items(source: bytes, rel_path: str) -> list[Item]:
    """Parse source bytes and build items for public module-level functions."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        tree = ast.parse(source, filename=rel_path)
        return [
            build_item(rel_path, node)
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and not node.name.startswith("_")
        ]


# ---------------------------------------------------------------- orchestration


def _skip(rel: str, reason: str) -> str:
    return f"Warning: skipped {rel}: {reason}"


def _os_reason(exc: OSError) -> str:
    return exc.strerror or type(exc).__name__


def _syntax_reason(exc: SyntaxError) -> str:
    return "syntax error" if exc.lineno is None else f"syntax error at line {exc.lineno}"


def _extract_one(root: Path, path: Path) -> tuple[list[Item], str | None]:
    """Return (items, warning) for one file; a warning means the whole file was skipped."""
    rel = path.relative_to(root).as_posix()
    try:
        source = path.read_bytes()
    except OSError as exc:
        return [], _skip(rel, f"cannot read file ({_os_reason(exc)})")
    try:
        return extract_file_items(source, rel), None
    except SyntaxError as exc:
        return [], _skip(rel, _syntax_reason(exc))
    except Exception as exc:  # noqa: BLE001  # per-file catch-all (DR-24); parse and Item building only
        return [], _skip(rel, f"cannot parse file ({type(exc).__name__})")


def _keep_last(items: list[Item]) -> tuple[list[Item], list[str]]:
    kept: dict[str, Item] = {}
    warns: list[str] = []
    for item in items:
        if item.key in kept:
            warns.append(f"Warning: duplicate definition {item.key}; using the last one")
        kept[item.key] = item
    return list(kept.values()), warns


def extract_items(root: Path, files: list[Path]) -> tuple[list[Item], list[str]]:
    items: list[Item] = []
    warns: list[str] = []
    for path in files:
        file_items, warning = _extract_one(root, path)
        if warning is not None:
            warns.append(warning)
            continue
        file_items, dup_warns = _keep_last(file_items)
        items.extend(file_items)
        warns.extend(dup_warns)
    items.sort(key=lambda i: (i.rel_path, i.lineno, i.name))
    return items, warns
