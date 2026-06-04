from __future__ import annotations
import json
import os
import re
import time
import logging
from typing import Any

from google import genai
from google.genai import types as genai_types
from openai import OpenAI

from app.models.schemas import SubQuery

logger = logging.getLogger(__name__)

GEMINI_MODEL = "gemini-1.5-flash"
OPENROUTER_MODEL = os.environ.get("OPENROUTER_MODEL", "google/gemini-2.0-flash-001")
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

MAX_RETRIES = 3
BACKOFF_BASE = 1.5  # seconds

QUERY_TYPES = [
    "comparative",
    "feature_specific",
    "use_case",
    "trust_signals",
    "how_to",
    "definitional",
]

SYSTEM_PROMPT = """\
You are a search-query decomposition engine. Given a target search query, generate 10–15 sub-queries \
that an AI search engine would use to build a comprehensive answer. You MUST produce at least 2 \
sub-queries for EACH of these 6 types: comparative, feature_specific, use_case, trust_signals, \
how_to, definitional.

Return ONLY a valid JSON object — no markdown fences, no explanation, no trailing text.
The JSON must match this exact schema:

{
  "sub_queries": [
    {"type": "<one of the 6 types>", "query": "<the sub-query string>"},
    ...
  ]
}

Rules:
- The "type" field must be exactly one of: comparative, feature_specific, use_case, trust_signals, how_to, definitional
- Each sub-query must be a realistic, standalone search query (not a sentence fragment)
- Do not add any keys other than "sub_queries", "type", and "query"
- Do not wrap the JSON in markdown code blocks
- Generate at least 2 entries per type (12 minimum, 15 maximum)

Example for target_query = "best project management software for remote teams":
{
  "sub_queries": [
    {"type": "comparative", "query": "Asana vs Monday vs Notion for remote team project management"},
    {"type": "comparative", "query": "ClickUp vs Jira for distributed engineering teams"},
    {"type": "feature_specific", "query": "project management software with async video updates for remote teams"},
    {"type": "feature_specific", "query": "remote team PM tool with time zone overlap visualization"},
    {"type": "use_case", "query": "project management software for fully remote startup with 10 people"},
    {"type": "use_case", "query": "PM tool for remote agency managing client deliverables across time zones"},
    {"type": "trust_signals", "query": "project management software for remote teams reviews 2025"},
    {"type": "trust_signals", "query": "remote PM tool case studies enterprise companies"},
    {"type": "how_to", "query": "how to set up project management workflows for a remote team"},
    {"type": "how_to", "query": "how to track remote team productivity with project management software"},
    {"type": "definitional", "query": "what is asynchronous project management for remote teams"},
    {"type": "definitional", "query": "what features define remote-first project management software"}
  ]
}
"""


def _extract_json(text: str) -> dict[str, Any]:
    """Extract the first JSON object from a string, even if wrapped in markdown."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError("No JSON object found in LLM response")
    return json.loads(match.group())


def _validate_sub_queries(data: dict[str, Any]) -> list[SubQuery]:
    raw = data.get("sub_queries", [])
    if not isinstance(raw, list):
        raise ValueError("'sub_queries' must be a list")

    result: list[SubQuery] = []
    seen_types: dict[str, int] = {}
    for item in raw:
        if not isinstance(item, dict):
            continue
        q_type = item.get("type", "")
        if q_type not in QUERY_TYPES:
            logger.warning("Skipping unknown query type: %s", q_type)
            continue
        result.append(SubQuery(type=q_type, query=str(item.get("query", ""))))
        seen_types[q_type] = seen_types.get(q_type, 0) + 1

    missing = [t for t in QUERY_TYPES if seen_types.get(t, 0) < 2]
    if missing:
        logger.warning("LLM returned fewer than 2 sub-queries for types: %s", missing)

    if len(result) < 10:
        raise ValueError(f"Only {len(result)} valid sub-queries returned (minimum 10)")

    return result


def _call_openrouter(target_query: str, api_key: str) -> tuple[list[SubQuery], str]:
    client = OpenAI(api_key=api_key, base_url=OPENROUTER_BASE_URL)
    model = OPENROUTER_MODEL

    last_error: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": f'target_query: "{target_query}"'},
                ],
                temperature=0.4,
                response_format={"type": "json_object"},
            )
            raw_text = response.choices[0].message.content or ""
            data = _extract_json(raw_text)
            return _validate_sub_queries(data), model
        except (json.JSONDecodeError, ValueError, KeyError) as exc:
            last_error = exc
            logger.warning("OpenRouter attempt %d/%d failed: %s", attempt, MAX_RETRIES, exc)
            if attempt < MAX_RETRIES:
                time.sleep(BACKOFF_BASE ** attempt)
        except Exception as exc:
            last_error = exc
            logger.warning("OpenRouter attempt %d/%d error: %s", attempt, MAX_RETRIES, exc)
            if attempt < MAX_RETRIES:
                time.sleep(BACKOFF_BASE ** attempt)

    raise RuntimeError(
        f"Fan-out generation failed after {MAX_RETRIES} retries. "
        f"Last error: {type(last_error).__name__}: {last_error}"
    )


def _call_gemini(target_query: str, api_key: str) -> tuple[list[SubQuery], str]:
    client = genai.Client(api_key=api_key)

    last_error: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=f'target_query: "{target_query}"',
                config=genai_types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    temperature=0.4,
                    response_mime_type="application/json",
                ),
            )
            data = _extract_json(response.text)
            return _validate_sub_queries(data), GEMINI_MODEL
        except (json.JSONDecodeError, ValueError, KeyError) as exc:
            last_error = exc
            logger.warning("Gemini attempt %d/%d failed: %s", attempt, MAX_RETRIES, exc)
            if attempt < MAX_RETRIES:
                time.sleep(BACKOFF_BASE ** attempt)
        except Exception as exc:
            last_error = exc
            logger.warning("Gemini attempt %d/%d error: %s", attempt, MAX_RETRIES, exc)
            if attempt < MAX_RETRIES:
                time.sleep(BACKOFF_BASE ** attempt)

    raise RuntimeError(
        f"Fan-out generation failed after {MAX_RETRIES} retries. "
        f"Last error: {type(last_error).__name__}: {last_error}"
    )


def _call_llm(target_query: str) -> tuple[list[SubQuery], str]:
    openrouter_key = os.environ.get("OPENROUTER_API_KEY")
    if openrouter_key:
        logger.info("Using OpenRouter (%s)", OPENROUTER_MODEL)
        return _call_openrouter(target_query, openrouter_key)

    gemini_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if gemini_key:
        logger.info("Using Gemini (%s)", GEMINI_MODEL)
        return _call_gemini(target_query, gemini_key)

    raise EnvironmentError(
        "No LLM API key found. Set OPENROUTER_API_KEY or GEMINI_API_KEY."
    )


async def generate_sub_queries(target_query: str) -> tuple[list[SubQuery], str]:
    """Returns (sub_queries, model_name)."""
    return _call_llm(target_query)
