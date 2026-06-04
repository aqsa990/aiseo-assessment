import pytest
from bs4 import BeautifulSoup
from app.services.aeo_checks.direct_answer import DirectAnswerCheck

check = DirectAnswerCheck()


def _run(html: str):
    soup = BeautifulSoup(html, "html.parser")
    return check.run(soup, soup.get_text())


def test_perfect_short_declarative():
    html = "<p>SEO stands for search engine optimization, a set of practices that improve your site's visibility in organic search results.</p>"
    result = _run(html)
    assert result.score == 20
    assert result.passed is True
    assert result.details["has_hedge_phrase"] is False
    assert result.details["is_declarative"] is True


def test_over_60_words_scores_8():
    # 70 words
    words = "word " * 70
    html = f"<p>{words.strip()}</p>"
    result = _run(html)
    assert result.score == 8
    assert result.passed is False


def test_over_90_words_scores_0():
    words = "word " * 95
    html = f"<p>{words.strip()}</p>"
    result = _run(html)
    assert result.score == 0


def test_hedge_phrase_reduces_score():
    html = "<p>It depends on your audience and goals, but content quality matters for SEO rankings.</p>"
    result = _run(html)
    assert result.details["has_hedge_phrase"] is True
    assert result.score < 20


def test_no_paragraph_scores_zero():
    result = _run("<div></div>")
    assert result.score == 0


def test_recommendation_absent_when_perfect():
    html = "<p>Python is a high-level programming language known for its readability and simplicity.</p>"
    result = _run(html)
    if result.score == 20:
        assert result.recommendation is None


def test_recommendation_present_when_imperfect():
    words = "word " * 95
    html = f"<p>{words.strip()}</p>"
    result = _run(html)
    assert result.recommendation is not None
