import dataclasses

import pytest

from docsync.models import NOT_FOUND, DiffResult, Item, Route


def make_item(**kw):
    base = {
        "rel_path": "rel.py",
        "name": "name",
        "lineno": 1,
        "is_async": False,
        "params": (),
        "docstring": None,
        "routes": (),
    }
    base.update(kw)
    return Item(**base)


def test_not_found_constant():
    assert NOT_FOUND == "Not Found"


def test_item_key():
    assert make_item(rel_path="pkg/rel.py", name="name").key == "pkg/rel.py::name"


def test_route_and_item_frozen():
    route = Route(methods=("GET",), path="/x")
    with pytest.raises(dataclasses.FrozenInstanceError):
        route.path = "/y"
    item = make_item(routes=(route,))
    with pytest.raises(dataclasses.FrozenInstanceError):
        item.name = "other"


def test_diff_result_frozen():
    result = DiffResult((), (), (), False)
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.added = ("a",)


def test_in_sync_only_when_everything_empty():
    assert DiffResult((), (), (), False).in_sync is True


@pytest.mark.parametrize(
    "result",
    [
        DiffResult(("a",), (), (), False),
        DiffResult((), ("a",), (), False),
        DiffResult((), (), ("a",), False),
        DiffResult((), (), (), True),
    ],
)
def test_not_in_sync(result):
    assert result.in_sync is False
