# AEGIS — Implementation Notes

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt

# For CPU-only torch (saves ~900 MB vs the CUDA build):
pip install torch --index-url https://download.pytorch.org/whl/cpu
```

### 2. Download the spaCy model

```bash
python -m spacy download en_core_web_lg
# fallback if storage is tight:
python -m spacy download en_core_web_sm
```

### 3. Set environment variables

```bash
cp .env.example .env
# edit .env and add your Gemini API key
```

Or export directly:

```bash
export GEMINI_API_KEY=your_key_here
```

### 4. Run the server

```bash
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

### 5. Run tests

```bash
pytest tests/ -v
```

---

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `GEMINI_API_KEY` | Yes (for `/api/fanout/generate`) | Google Gemini API key |
| `GOOGLE_API_KEY` | Alternative | Checked as fallback |

The AEO scorer (`/api/aeo/analyze`) requires no API keys — fully local.

---

## API Endpoints

### `POST /api/aeo/analyze`

```bash
# URL input
curl -X POST http://localhost:8000/api/aeo/analyze \
  -H "Content-Type: application/json" \
  -d '{"input_type": "url", "input_value": "https://example.com"}'

# Text / HTML input
curl -X POST http://localhost:8000/api/aeo/analyze \
  -H "Content-Type: application/json" \
  -d '{"input_type": "text", "input_value": "<h1>Title</h1><p>Python is a high-level language.</p>"}'
```

### `POST /api/fanout/generate`

```bash
# Sub-queries only
curl -X POST http://localhost:8000/api/fanout/generate \
  -H "Content-Type: application/json" \
  -d '{"target_query": "best AI writing tool for SEO"}'

# With gap analysis
curl -X POST http://localhost:8000/api/fanout/generate \
  -H "Content-Type: application/json" \
  -d '{"target_query": "best AI writing tool for SEO", "existing_content": "Your article text..."}'
```

---

## What Was Completed vs Skipped

| Item | Status |
|------|--------|
| Feature 1 — AEO Content Scorer | ✅ Complete |
| Check A — Direct Answer Detection | ✅ Complete |
| Check B — H-tag Hierarchy Checker | ✅ Complete |
| Check C — Snippet Readability Scorer | ✅ Complete |
| Feature 2 — Query Fan-Out Engine | ✅ Complete |
| LLM prompt with structured JSON output | ✅ Complete |
| Retry logic with exponential backoff | ✅ Complete |
| Semantic gap analysis with cosine similarity | ✅ Complete |
| Unit tests — all three AEO check functions | ✅ Complete |
| LLM mock test + JSON parsing tests | ✅ Complete |
| Prompt iteration log (`PROMPT_LOG.md`) | ✅ Complete |

Nothing was skipped.

---

## Prompt Design Decisions

See `PROMPT_LOG.md` for full iteration history. Key decisions:

**Using `response_mime_type="application/json"`** — Gemini's native JSON mode eliminates markdown fences without needing to strip them in post-processing. Combined with an explicit schema example in the system prompt, this gives 100% valid-JSON responses in testing.

**Concrete example in the prompt** — Using a *different* topic ("project management software") from the one being queried prevents the model from anchoring on the example's specific phrasing while still anchoring the output structure.

**Temperature 0.4** — Low enough for consistent JSON structure, high enough that sub-queries aren't templated copies of each other. At 0.0 the model would often return near-identical sub-queries across types.

**Minimum count set to 12 in the prompt, validated at 10** — Gives the validator a 2-query buffer against unknown-type filtering without requiring the model to hit an exact number.

---

## Gap Analysis Threshold

I kept **0.72** after manual validation. At this value:
- Two sentences discussing the same specific concept score ~0.75–0.85
- Topically related but distinct intents score ~0.50–0.68
- The threshold sits at the intent-boundary, not just the keyword-cluster boundary

To tune this in production:
1. Collect (query, content_chunk, covered: bool) labels from user feedback
2. Sweep thresholds from 0.60 to 0.85 in 0.02 steps
3. Pick the value that maximises F1 on the labelled set
4. Expect domain variance: informational content may warrant 0.68, highly specific technical content may need 0.76+

---

## Key Engineering Decisions

### LLM JSON reliability

Three layers of defence:
1. `response_mime_type="application/json"` — forces valid JSON at the model level
2. `_extract_json()` — regex fallback strips markdown fences if the model ignores the MIME type
3. `_validate_sub_queries()` — filters unknown types, raises `ValueError` if fewer than 10 valid sub-queries survive; the retry loop catches this and re-calls the LLM up to 3× with 1.5× exponential backoff

### Embedding model choice

**`all-MiniLM-L6-v2`** over `all-mpnet-base-v2`:
- ~5× faster inference (22ms vs 120ms per batch on CPU)
- Only ~1–2pp accuracy difference on MTEB benchmarks
- For a synchronous API running embeddings on every request, the latency win outweighs the marginal accuracy loss

In production: use `all-mpnet-base-v2` for offline batch analysis where accuracy > latency.

### Content parsing robustness

| Scenario | Handling |
|----------|----------|
| No `<p>` tag | Falls back to first double-newline block > 20 chars |
| JS-heavy page | Returns score with empty-content recommendations (no crash) |
| Login-walled page | `422 url_fetch_failed` with HTTP status in `detail` |
| Timeout | `422 url_fetch_failed` with "Connection timeout after 10s" |

### Async vs sync

Endpoints are `async`. The Gemini SDK call is synchronous (runs in the event loop) — acceptable for a dev/demo service. In production, wrap with `asyncio.to_thread()` or use the async Gemini SDK to avoid blocking the loop during the 1–3s LLM round trip.

---

## What I'd Improve With More Time

1. **`asyncio.to_thread()` for LLM + embedding calls** — prevents event loop blocking under concurrent load
2. **spaCy model at startup** — load via FastAPI `lifespan` to eliminate first-request cold-start (~2s)
3. **Request-level embedding cache** — hash the content, skip re-encoding identical inputs
4. **JS rendering fallback** — Playwright path triggered when fetched HTML body < 500 chars
5. **Threshold A/B testing** — instrument similarity scores in logs so the 0.72 cutoff can be data-driven over time
