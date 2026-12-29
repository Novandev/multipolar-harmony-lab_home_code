"""Parser acceptance tests — the P5 assistant's acceptance criteria.

These run RED until parse() is implemented (NotImplementedError);
that red is a TODO red, not a defect red.
"""

import pytest

from conftest import progression

from mhl.parser import parse


def test_simple_three_sentence_text_parses():
    prog = parse("Cmaj: | C | Am7 | F G | Cmaj7 | || Gmaj: | G | C | D7 | G | "
                 "|| Amin: | Am | Dm | Em7 | Am | || Fmaj: | F | Bb | C | F |")
    assert prog.n_bars == 16
    assert len(prog.sentences) == 4
    assert [s.key.name() for s in prog.sentences] == ["Cmaj", "Gmaj", "Amin", "Fmaj"]
    assert [c.symbol() for c in prog.sentences[0].chord_events] == \
        ["C", "Am7", "F", "G", "Cmaj7"]


def test_borrow_markers_parse_as_data():
    prog = parse("Cmaj: | C | ◦Ab | G | C | || Cmin: | Cm | +E | Fm | Cm | "
                 "|| Gmaj: | G | C | D | G | || Cmaj: | C | F | G | C |")
    first_borrowed = prog.sentences[0].bars[1][0]
    assert first_borrowed.borrow == "◦"
    assert first_borrowed.symbol() == "◦Ab"
    second_borrowed = prog.sentences[1].bars[1][0]
    assert second_borrowed.borrow == "+"
    assert second_borrowed.root == 4  # E


def test_whitespace_free_format_parses():
    prog = parse("Cmaj:|C|F|G|C||Gmaj:|G|C|D|G||Cmaj:|C|F|G|C||"
                 "Amin:|Am|Dm|Em|Am|")
    assert prog.n_bars == 16


def test_min7_normalizes_to_m7_quality():
    prog = parse("Amin: | Am | Dmin7 | Em | Am | || Cmaj: | C | F | G | C | "
                 "|| Fmaj: | F | Bb | C | F | || Gmaj: | G | C | D | G |")
    dmin7 = prog.sentences[0].bars[1][0]
    assert dmin7.quality == "m7"


def test_unknown_quality_fails_loudly_naming_sentence_and_bar():
    with pytest.raises(ValueError, match="sentence 1.*bar 2"):
        parse("Cmaj: | C | Cm9 | G | C | || Gmaj: | G | C | D | G | "
              "|| Amin: | Am | Dm | Em | Am | || Fmaj: | F | Bb | C | F |")


def test_bad_key_fails_loudly():
    with pytest.raises(ValueError):
        parse("Cdorian: | C | F | G | C | || Gmaj: | G | C | D | G | "
              "|| Amin: | Am | Dm | Em | Am | || Fmaj: | F | Bb | C | F |")


def test_empty_bar_fails_loudly():
    with pytest.raises(ValueError, match="bar"):
        parse("Cmaj: | C | | G | C | || Gmaj: | G | C | D | G | "
              "|| Amin: | Am | Dm | Em | Am | || Fmaj: | F | Bb | C | F |")


def test_shape_illegal_text_raises_from_constructors():
    # Format-correct but only 3 sentences — the Progression constructor's
    # ValueError propagates unchanged.
    with pytest.raises(ValueError, match="sentences"):
        parse("Cmaj: | C | F | G | C | || Gmaj: | G | C | D | G | "
              "|| Amin: | Am | Dm | Em | Am |")


def test_parse_result_reaches_a_legal_checker_verdict(rules):
    """Round trip with the checker: a legal text admits empty."""
    from mhl.checker import check
    prog = parse("Cmaj: | C | F | G | C | || Amin: | Am | Dm | Em | Am | "
                 "|| Fmaj: | F | Dm | Bb | F | || Cmaj: | C | F | G | C |")
    assert check(prog, rules) == []
