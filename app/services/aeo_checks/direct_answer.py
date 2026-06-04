from __future__ import annotations
import spacy
from bs4 import BeautifulSoup
from app.models.schemas import CheckResult
from app.services.aeo_checks.base import BaseCheck
from app.services.content_parser import extract_first_paragraph

_HEDGE_PHRASES = {
    "it depends",
    "may vary",
    "in some cases",
    "this varies",
    "generally speaking",
}

_nlp: spacy.language.Language | None = None


def _get_nlp() -> spacy.language.Language:
    global _nlp
    if _nlp is None:
        try:
            _nlp = spacy.load("en_core_web_lg")
        except OSError:
            _nlp = spacy.load("en_core_web_sm")
    return _nlp


def _is_declarative(text: str) -> bool:
    """Return True if the text contains a subject + root verb (declarative sentence)."""
    nlp = _get_nlp()
    doc = nlp(text)
    for sent in doc.sents:
        has_subject = any(tok.dep_ in {"nsubj", "nsubjpass"} for tok in sent)
        has_root = any(tok.dep_ == "ROOT" and tok.pos_ in {"VERB", "AUX"} for tok in sent)
        if has_subject and has_root:
            return True
    return False


def _has_hedge(text: str) -> bool:
    lower = text.lower()
    return any(phrase in lower for phrase in _HEDGE_PHRASES)


class DirectAnswerCheck(BaseCheck):
    check_id = "direct_answer"
    name = "Direct Answer Detection"
    max_score = 20

    def run(self, soup: BeautifulSoup, plain_text: str) -> CheckResult:
        first_para = extract_first_paragraph(soup)
        words = first_para.split()
        word_count = len(words)
        has_hedge = _has_hedge(first_para)
        is_declarative = _is_declarative(first_para) if first_para else False

        if word_count == 0:
            score = 0
        elif word_count <= 60 and is_declarative and not has_hedge:
            score = 20
        elif word_count <= 60:
            score = 12
        elif word_count <= 90:
            score = 8
        else:
            score = 0

        passed = score == 20

        if passed:
            rec = None
        elif word_count > 90:
            rec = f"Your opening paragraph is {word_count} words. Trim it to under 60 words with a direct, declarative answer."
        elif word_count > 60:
            rec = f"Your opening paragraph is {word_count} words. Trim it to under 60 words."
        elif has_hedge:
            rec = "Remove hedging language (e.g. 'it depends', 'may vary') from the opening paragraph."
        else:
            rec = "Ensure the opening paragraph is a complete declarative sentence with a clear subject and verb."

        return CheckResult(
            check_id=self.check_id,
            name=self.name,
            passed=passed,
            score=score,
            max_score=self.max_score,
            details={
                "word_count": word_count,
                "threshold": 60,
                "is_declarative": is_declarative,
                "has_hedge_phrase": has_hedge,
                "first_paragraph_preview": first_para[:120],
            },
            recommendation=rec,
        )
