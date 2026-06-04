from __future__ import annotations
import re
import textstat
from bs4 import BeautifulSoup
from app.models.schemas import CheckResult
from app.services.aeo_checks.base import BaseCheck
from app.services.content_parser import strip_boilerplate, get_plain_text


def _syllable_density(sentence: str) -> float:
    words = sentence.split()
    if not words:
        return 0.0
    total_syllables = sum(textstat.syllable_count(w) for w in words)
    return total_syllables / len(words)


def _top_complex_sentences(text: str, n: int = 3) -> list[str]:
    # Split on sentence terminators AND newlines (headings have no period)
    sentences = re.split(r"(?<=[.!?])\s+|\n+", text)
    sentences = [s.strip() for s in sentences if len(s.split()) >= 5]
    ranked = sorted(sentences, key=_syllable_density, reverse=True)
    return ranked[:n]


def _score_fk(grade: float) -> int:
    if 7 <= grade <= 9:
        return 20
    if grade in (6, 10) or 6 <= grade < 7 or 9 < grade <= 10:
        return 14
    if grade in (5, 11) or 5 <= grade < 6 or 10 < grade <= 11:
        return 8
    return 0


class ReadabilityCheck(BaseCheck):
    check_id = "readability"
    name = "Snippet Readability"
    max_score = 20

    def run(self, soup: BeautifulSoup, plain_text: str) -> CheckResult:
        clean_soup = strip_boilerplate(BeautifulSoup(str(soup), "html.parser"))
        # Use newline separator so heading text doesn't bleed into adjacent sentences
        text = clean_soup.get_text(separator="\n", strip=True)

        fk_grade = round(textstat.flesch_kincaid_grade(text), 1)
        score = _score_fk(fk_grade)
        passed = score == 20
        complex_sentences = _top_complex_sentences(text)

        if passed:
            rec = None
        elif fk_grade < 7:
            rec = f"Content reads at Grade {fk_grade}. Add more depth and detail to reach Grade 7–9."
        else:
            rec = f"Content reads at Grade {fk_grade}. Shorten sentences and replace technical jargon with plain language to reach Grade 7–9."

        return CheckResult(
            check_id=self.check_id,
            name=self.name,
            passed=passed,
            score=score,
            max_score=self.max_score,
            details={
                "fk_grade_level": fk_grade,
                "target_range": "7-9",
                "complex_sentences": complex_sentences,
            },
            recommendation=rec,
        )
