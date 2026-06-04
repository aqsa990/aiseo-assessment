from __future__ import annotations
import httpx
from fastapi import APIRouter, HTTPException
from bs4 import BeautifulSoup

from app.models.schemas import AEORequest, AEOResponse
from app.services.content_parser import fetch_html, parse_html, get_plain_text
from app.services.aeo_checks import ALL_CHECKS

router = APIRouter()

_SCORE_BANDS = [
    (85, "AEO Optimized ✅"),
    (65, "Needs Improvement 🟡"),
    (40, "Significant Gaps 🔴"),
    (0,  "Not AEO Ready ⛔"),
]


def _band(score: float) -> str:
    for threshold, label in _SCORE_BANDS:
        if score >= threshold:
            return label
    return "Not AEO Ready ⛔"


@router.post("/analyze", response_model=AEOResponse)
async def analyze(body: AEORequest) -> AEOResponse:
    if body.input_type == "url":
        try:
            raw_html = await fetch_html(body.input_value)
        except httpx.TimeoutException:
            raise HTTPException(
                status_code=422,
                detail={"error": "url_fetch_failed", "message": "Could not retrieve content from the provided URL.", "detail": "Connection timeout after 10s"},
            )
        except httpx.HTTPStatusError as exc:
            raise HTTPException(
                status_code=422,
                detail={"error": "url_fetch_failed", "message": "Could not retrieve content from the provided URL.", "detail": str(exc)},
            )
        except Exception as exc:
            raise HTTPException(
                status_code=422,
                detail={"error": "url_fetch_failed", "message": "Could not retrieve content from the provided URL.", "detail": str(exc)},
            )
    else:
        raw_html = body.input_value

    soup = parse_html(raw_html)
    plain_text = get_plain_text(soup)

    check_results = [check.run(soup, plain_text) for check in ALL_CHECKS]
    raw_score = sum(c.score for c in check_results)
    max_raw = sum(c.max_score for c in check_results)
    aeo_score = round((raw_score / max_raw) * 100, 1) if max_raw else 0.0

    return AEOResponse(
        aeo_score=aeo_score,
        band=_band(aeo_score),
        checks=check_results,
    )
