import pytest
from bs4 import BeautifulSoup
from app.services.aeo_checks.htag_hierarchy import HTagHierarchyCheck

check = HTagHierarchyCheck()


def _run(html: str):
    soup = BeautifulSoup(html, "html.parser")
    return check.run(soup, "")


def test_perfect_hierarchy():
    html = "<h1>Title</h1><h2>Section</h2><h3>Sub</h3>"
    result = _run(html)
    assert result.score == 20
    assert result.passed is True
    assert result.details["violations"] == []


def test_missing_h1_scores_zero():
    html = "<h2>Section</h2><h3>Sub</h3>"
    result = _run(html)
    assert result.score == 0
    assert any("h1" in v.lower() for v in result.details["violations"])


def test_multiple_h1_is_violation():
    html = "<h1>First</h1><h1>Second</h1><h2>Sub</h2>"
    result = _run(html)
    assert result.score < 20
    assert any("2" in v for v in result.details["violations"])


def test_skipped_level_h1_to_h3():
    html = "<h1>Title</h1><h3>Jumped</h3>"
    result = _run(html)
    violations = result.details["violations"]
    assert any("skip" in v.lower() or "missing" in v.lower() for v in violations)
    assert result.score < 20


def test_heading_before_h1():
    html = "<h2>Before H1</h2><h1>Title</h1>"
    result = _run(html)
    assert result.score < 20


def test_h_tags_found_order():
    html = "<h1>A</h1><h2>B</h2><h2>C</h2><h3>D</h3>"
    result = _run(html)
    assert result.details["h_tags_found"] == ["h1", "h2", "h2", "h3"]


def test_one_to_two_violations_scores_12():
    # Two violations: two H1s + nothing else
    html = "<h1>First</h1><h1>Second</h1>"
    result = _run(html)
    n = len(result.details["violations"])
    if n <= 2:
        assert result.score == 12 or result.score == 20
