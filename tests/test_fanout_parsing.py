import json
import pytest
from unittest.mock import MagicMock, patch
from app.services.fanout_engine import _extract_json, _validate_sub_queries, QUERY_TYPES


# ── JSON extraction ───────────────────────────────────────────────────────────

def test_extract_clean_json():
    payload = {"sub_queries": []}
    data = _extract_json(json.dumps(payload))
    assert data == payload


def test_extract_json_with_markdown_fence():
    payload = {"sub_queries": [{"type": "comparative", "query": "A vs B"}]}
    wrapped = f"```json\n{json.dumps(payload)}\n```"
    data = _extract_json(wrapped)
    assert data["sub_queries"][0]["type"] == "comparative"


def test_extract_json_with_preamble():
    payload = {"sub_queries": []}
    text = f"Sure! Here is the JSON:\n{json.dumps(payload)}"
    data = _extract_json(text)
    assert "sub_queries" in data


def test_extract_json_raises_on_no_json():
    with pytest.raises((ValueError, json.JSONDecodeError)):
        _extract_json("This is just plain text with no JSON.")


# ── Sub-query validation ──────────────────────────────────────────────────────

def _make_min_valid_payload() -> dict:
    items = []
    for qtype in QUERY_TYPES:
        for i in range(2):
            items.append({"type": qtype, "query": f"{qtype} query {i}"})
    return {"sub_queries": items}


def test_validate_accepts_valid_payload():
    data = _make_min_valid_payload()
    result = _validate_sub_queries(data)
    assert len(result) >= 10
    for sq in result:
        assert sq.type in QUERY_TYPES


def test_validate_rejects_too_few_queries():
    data = {"sub_queries": [{"type": "comparative", "query": "A vs B"}]}
    with pytest.raises(ValueError, match="minimum 10"):
        _validate_sub_queries(data)


def test_validate_skips_unknown_types():
    data = _make_min_valid_payload()
    data["sub_queries"].append({"type": "unknown_type", "query": "should be skipped"})
    result = _validate_sub_queries(data)
    assert all(sq.type in QUERY_TYPES for sq in result)


def test_validate_missing_sub_queries_key():
    with pytest.raises((ValueError, KeyError)):
        _validate_sub_queries({})


# ── LLM mock integration ──────────────────────────────────────────────────────

def test_llm_mock_returns_sub_queries():
    """Verify that generate_sub_queries parses a mocked LLM response correctly."""
    import asyncio
    from app.services.fanout_engine import generate_sub_queries

    valid_payload = _make_min_valid_payload()

    mock_response = MagicMock()
    mock_response.text = json.dumps(valid_payload)

    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = mock_response

    test_env = {"GEMINI_API_KEY": "test-key", "OPENROUTER_API_KEY": ""}
    with patch("app.services.fanout_engine.genai.Client", return_value=mock_client), \
         patch.dict("os.environ", test_env):
        result, model_name = asyncio.run(
            generate_sub_queries("best AI writing tool for SEO")
        )

    assert len(result) >= 10
    assert model_name == "gemini-1.5-flash"


def test_llm_mock_retries_on_bad_json():
    """Verify retry logic triggers on malformed JSON and eventually raises RuntimeError."""
    import asyncio
    from app.services.fanout_engine import generate_sub_queries

    mock_response = MagicMock()
    mock_response.text = "not valid json at all"

    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = mock_response

    test_env = {"GEMINI_API_KEY": "test-key", "OPENROUTER_API_KEY": ""}
    with patch("app.services.fanout_engine.genai.Client", return_value=mock_client), \
         patch("app.services.fanout_engine.time.sleep"), \
         patch.dict("os.environ", test_env):
        with pytest.raises(RuntimeError, match="retries"):
            asyncio.run(generate_sub_queries("test query"))
