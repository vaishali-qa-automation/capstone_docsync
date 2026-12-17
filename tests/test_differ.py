from docsync.differ import diff

DOC = "H\n\nA\nB\n"


def test_classification_sorted():
    exp = {"z": "1", "a": "2", "m": "new", "k": "same"}
    old = {"k": "same", "m": "old", "x": "9", "b": "9"}
    r = diff(exp, old, DOC, DOC)
    assert r.added == ("a", "z")
    assert r.updated == ("m",)
    assert r.removed == ("b", "x")
    assert not r.in_sync


def test_one_each():
    r = diff({"a": "1", "b": "new"}, {"b": "old", "c": "1"}, DOC, DOC)
    assert (r.added, r.updated, r.removed) == (("a",), ("b",), ("c",))


def test_in_sync():
    r = diff({"a": "1"}, {"a": "1"}, DOC, DOC)
    assert r.in_sync and not r.layout_differs


def test_absent_file():
    r = diff({"a": "1"}, {}, DOC, None)
    assert r.layout_differs and r.added == ("a",) and not r.in_sync


def test_zero_items_no_file_not_in_sync():
    assert not diff({}, {}, DOC, None).in_sync


def test_layout_drift_with_equal_maps():
    for text in ("B\nA\n", "X\n\nA\nB\n", "H\n\nA\nB", "H\n\nA\nextra\nB\n"):
        r = diff({"a": "1"}, {"a": "1"}, DOC, text)
        assert r.layout_differs and not r.added and not r.updated and not r.removed
