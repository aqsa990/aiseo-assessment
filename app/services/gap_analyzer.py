from __future__ import annotations
import re

import numpy as np
from sentence_transformers import SentenceTransformer

from app.models.schemas import GapSummary, SubQuery

SIMILARITY_THRESHOLD = 0.72
_MODEL_NAME = "all-MiniLM-L6-v2"

# all-MiniLM-L6-v2 is ~5x faster than all-mpnet-base-v2 with only marginal accuracy loss
# (~1–2pp on MTEB benchmarks). For a latency-sensitive API that may process many sub-queries
# per request, the speed win is worth it. In production we could run mpnet offline for batch
# jobs where accuracy is more important than p95 latency.

_model: SentenceTransformer | None = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer(_MODEL_NAME)
    return _model


def _split_sentences(text: str) -> list[str]:
    chunks = re.split(r"(?<=[.!?])\s+", text)
    return [c.strip() for c in chunks if len(c.split()) >= 5]


def analyze_gaps(
    sub_queries: list[SubQuery], content: str
) -> tuple[list[SubQuery], GapSummary]:
    model = _get_model()

    chunks = _split_sentences(content)
    if not chunks:
        chunks = [content[:500]]  # fallback: treat whole content as one chunk

    # Encode and L2-normalize everything
    content_embeddings: np.ndarray = model.encode(chunks, normalize_embeddings=True)
    query_texts = [sq.query for sq in sub_queries]
    query_embeddings: np.ndarray = model.encode(query_texts, normalize_embeddings=True)

    annotated: list[SubQuery] = []
    for sq, q_emb in zip(sub_queries, query_embeddings):
        sims = content_embeddings @ q_emb  # vectorized dot product
        max_sim = float(np.max(sims))
        annotated.append(
            SubQuery(
                type=sq.type,
                query=sq.query,
                covered=max_sim >= SIMILARITY_THRESHOLD,
                similarity_score=round(max_sim, 4),
            )
        )

    covered_list = [sq for sq in annotated if sq.covered]
    missing_list = [sq for sq in annotated if not sq.covered]
    covered_types = list({sq.type for sq in covered_list})
    missing_types = list({sq.type for sq in missing_list} - set(covered_types))
    total = len(annotated)
    covered_count = len(covered_list)

    summary = GapSummary(
        covered=covered_count,
        total=total,
        coverage_percent=round((covered_count / total) * 100, 1) if total else 0.0,
        covered_types=covered_types,
        missing_types=missing_types,
    )

    return annotated, summary
