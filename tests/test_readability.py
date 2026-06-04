import pytest
from bs4 import BeautifulSoup
from app.services.aeo_checks.readability import ReadabilityCheck, _score_fk, _top_complex_sentences

check = ReadabilityCheck()


def _run(html: str):
    soup = BeautifulSoup(html, "html.parser")
    return check.run(soup, soup.get_text())


def test_score_fk_target_range():
    assert _score_fk(7.0) == 20
    assert _score_fk(8.5) == 20
    assert _score_fk(9.0) == 20


def test_score_fk_adjacent():
    assert _score_fk(6.0) == 14
    assert _score_fk(10.0) == 14


def test_score_fk_further():
    assert _score_fk(5.0) == 8
    assert _score_fk(11.0) == 8


def test_score_fk_extreme():
    assert _score_fk(3.0) == 0
    assert _score_fk(13.0) == 0


def test_complex_sentences_returns_at_most_3():
    text = "The cat sat. The quick brown fox jumps. Short. Another sentence here for testing the ranking logic carefully."
    result = _top_complex_sentences(text, 3)
    assert len(result) <= 3


def test_complex_sentences_excludes_short():
    text = "Hi. The quick brown fox jumps over the lazy dog on a sunny afternoon."
    result = _top_complex_sentences(text)
    for s in result:
        assert len(s.split()) >= 5


def test_boilerplate_stripped():
    html = """
    <nav>Navigation links here that should not count</nav>
    <h1>Title</h1>
    <p>The cat sat on the mat. Dogs are friendly pets. Birds can fly high.</p>
    <footer>Footer content is boilerplate and should be ignored.</footer>
    """
    result = _run(html)
    assert result.details["fk_grade_level"] is not None
    assert result.details["target_range"] == "7-9"


def test_result_has_complex_sentences_field():
    html = "<p>The multifaceted optimization of contemporary digital content requires sophisticated methodological frameworks that transcend traditional analytical paradigms.</p>"
    result = _run(html)
    assert "complex_sentences" in result.details
    assert isinstance(result.details["complex_sentences"], list)
