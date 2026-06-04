from __future__ import annotations
from fastapi import APIRouter, HTTPException

from app.models.schemas import FanOutRequest, FanOutResponse
from app.services.fanout_engine import generate_sub_queries
from app.services.gap_analyzer import analyze_gaps

router = APIRouter()


@router.post("/generate", response_model=FanOutResponse)
async def generate(body: FanOutRequest) -> FanOutResponse:
    try:
        sub_queries, model_used = await generate_sub_queries(body.target_query)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "error": "llm_unavailable",
                "message": "Fan-out generation failed. The LLM returned an invalid response after 3 retries.",
                "detail": str(exc),
            },
        )
    except EnvironmentError as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "error": "llm_unavailable",
                "message": "LLM API key not configured.",
                "detail": str(exc),
            },
        )

    gap_summary = None
    if body.existing_content:
        sub_queries, gap_summary = analyze_gaps(sub_queries, body.existing_content)

    return FanOutResponse(
        target_query=body.target_query,
        model_used=model_used,
        total_sub_queries=len(sub_queries),
        sub_queries=sub_queries,
        gap_summary=gap_summary,
    )
