from __future__ import annotations
from bs4 import BeautifulSoup, Tag
from app.models.schemas import CheckResult
from app.services.aeo_checks.base import BaseCheck

_HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}


class HTagHierarchyCheck(BaseCheck):
    check_id = "htag_hierarchy"
    name = "H-tag Hierarchy"
    max_score = 20

    def run(self, soup: BeautifulSoup, plain_text: str) -> CheckResult:
        tags = [
            t.name
            for t in soup.find_all(_HEADING_TAGS)
            if isinstance(t, Tag) and t.name
        ]

        violations: list[str] = []

        h1_count = tags.count("h1")
        if h1_count == 0:
            violations.append("No <h1> found — every page must have exactly one H1.")
        elif h1_count > 1:
            violations.append(f"Found {h1_count} <h1> tags — exactly one H1 is required.")

        if tags and tags[0] != "h1":
            violations.append(f"First heading is <{tags[0]}>, not <h1>.")

        # Check for skipped levels
        seen_h1 = False
        for i, tag in enumerate(tags):
            if tag == "h1":
                seen_h1 = True
                continue
            if not seen_h1:
                violations.append(f"<{tag}> appears before any <h1>.")
                continue
            level = int(tag[1])
            # Find the previous heading level
            prev_levels = [int(t[1]) for t in tags[:i] if t in _HEADING_TAGS]
            if prev_levels:
                prev = prev_levels[-1]
                if level > prev + 1:
                    violations.append(
                        f"Heading level skipped: <h{prev}> → <h{level}> (missing <h{prev + 1}>)."
                    )

        n = len(violations)
        if h1_count == 0:
            score = 0
        elif n == 0:
            score = 20
        elif n <= 2:
            score = 12
        else:
            score = 0

        passed = score == 20

        if passed:
            rec = None
        elif h1_count == 0:
            rec = "Add a single <h1> tag at the top of your content."
        elif n >= 3:
            rec = f"{n} heading violations found. Fix skipped levels and ensure a single H1."
        else:
            rec = f"{n} heading violation(s) found: {violations[0]}"

        return CheckResult(
            check_id=self.check_id,
            name=self.name,
            passed=passed,
            score=score,
            max_score=self.max_score,
            details={
                "violations": violations,
                "h_tags_found": tags,
            },
            recommendation=rec,
        )
