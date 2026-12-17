"""T-07: Flask route detection."""

from __future__ import annotations

import pytest

from conftest import make_project
from docsync.extractor import extract_items
from docsync.models import NOT_FOUND, Route


def routes_of(tmp_path, source):
    make_project(tmp_path, {"app.py": source})
    items, warns = extract_items(tmp_path, [tmp_path / "app.py"])
    assert warns == []
    assert len(items) == 1
    return items[0].routes


def test_route_with_methods(tmp_path):
    src = '@app.route("/users", methods=["POST"])\ndef f():\n    pass\n'
    assert routes_of(tmp_path, src) == (Route(("POST",), "/users"),)


def test_route_default_get(tmp_path):
    assert routes_of(tmp_path, '@app.route("/")\ndef f():\n    pass\n') == (Route(("GET",), "/"),)


@pytest.mark.parametrize("attr", ["get", "post", "put", "delete", "patch"])
def test_shortcuts(tmp_path, attr):
    src = f'@app.{attr}("/x")\ndef f():\n    pass\n'
    assert routes_of(tmp_path, src) == (Route((attr.upper(),), "/x"),)


def test_methods_uppercased_and_deduplicated(tmp_path):
    src = '@app.route("/a", methods=["post", "get", "POST"])\ndef f():\n    pass\n'
    assert routes_of(tmp_path, src)[0].methods == ("POST", "GET")


def test_methods_tuple_literal(tmp_path):
    src = '@app.route("/a", methods=("get", "put"))\ndef f():\n    pass\n'
    assert routes_of(tmp_path, src)[0].methods == ("GET", "PUT")


@pytest.mark.parametrize(
    "methods", ["METHODS", "[m]", '["GET", m]', "[]", '["GE`T"]', "[1]", '["GE\\nT"]']
)
def test_non_literal_methods(tmp_path, methods):
    src = f'@app.route("/a", methods={methods})\ndef f():\n    pass\n'
    assert routes_of(tmp_path, src)[0] == Route((NOT_FOUND,), "/a")


def test_variable_path(tmp_path):
    assert routes_of(tmp_path, "@app.route(PATH)\ndef f():\n    pass\n")[0].path == NOT_FOUND


def test_fstring_path(tmp_path):
    src = '@app.route(f"/u/{x}")\ndef f():\n    pass\n'
    assert routes_of(tmp_path, src)[0].path == NOT_FOUND


def test_missing_path(tmp_path):
    assert routes_of(tmp_path, "@app.route()\ndef f():\n    pass\n")[0].path == NOT_FOUND


def test_rule_keyword(tmp_path):
    src = '@app.route(rule="/r")\ndef f():\n    pass\n'
    assert routes_of(tmp_path, src) == (Route(("GET",), "/r"),)


def test_bare_decorator_is_not_a_route(tmp_path):
    assert routes_of(tmp_path, "@app.route\ndef f():\n    pass\n") == ()


def test_other_decorators_ignored(tmp_path):
    src = '@cache.memoize(5)\n@login_required\n@app.post("/p")\ndef f():\n    pass\n'
    assert routes_of(tmp_path, src) == (Route(("POST",), "/p"),)


def test_two_route_decorators_one_item(tmp_path):
    src = '@app.route("/a")\n@app.post("/b")\ndef f():\n    pass\n'
    assert routes_of(tmp_path, src) == (Route(("GET",), "/a"), Route(("POST",), "/b"))


def test_fr6_three_plain_two_routes_gives_five_items(tmp_path):
    src = (
        "def p1():\n    pass\n"
        "def p2():\n    pass\n"
        "def p3():\n    pass\n"
        '@app.route("/a")\ndef r1():\n    pass\n'
        '@app.post("/b")\n@app.get("/b")\ndef r2():\n    pass\n'
    )
    make_project(tmp_path, {"app.py": src})
    items, _ = extract_items(tmp_path, [tmp_path / "app.py"])
    assert len(items) == 5
    assert [len(i.routes) for i in items] == [0, 0, 0, 1, 2]


@pytest.mark.parametrize("path", ['"/a`b"', '"/a\\nb"', '"/a\\udc80"', '"/a\\x00"', '"/a\\x85"'])
def test_unsafe_path_is_not_found(tmp_path, path):
    src = f"@app.route({path})\ndef f():\n    pass\n"
    assert routes_of(tmp_path, src)[0].path == NOT_FOUND


def test_async_route(tmp_path):
    make_project(tmp_path, {"app.py": '@app.get("/x")\nasync def f():\n    pass\n'})
    items, _ = extract_items(tmp_path, [tmp_path / "app.py"])
    assert items[0].is_async and items[0].routes == (Route(("GET",), "/x"),)
