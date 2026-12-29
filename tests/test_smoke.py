"""Smoke: the package imports and the module map is what M01 fixed."""


def test_package_imports():
    import mhl
    import mhl.chords
    import mhl.keys
    import mhl.progression
    import mhl.grammar
    import mhl.checker
    import mhl.parser
    import mhl.generator


def test_module_map_docstring_names_the_six_modules():
    import mhl
    doc = mhl.__doc__
    for name in ("chords", "keys", "parser", "grammar", "checker",
                 "generator"):
        assert name in doc


def test_stdlib_only_no_numpy_import():
    """PLAN.md: hand-rolled at M01 — numpy is not a Day-1 dependency."""
    import mhl.chords, mhl.keys, mhl.progression, mhl.grammar, mhl.checker
    import sys
    assert "numpy" not in sys.modules
