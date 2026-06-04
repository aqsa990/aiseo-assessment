# Prompt Iteration Log — Query Fan-Out Engine

## Iteration 1 — First Draft

**Prompt:**
```
Given the query: "{target_query}", generate 10-15 sub-queries across these types:
comparative, feature_specific, use_case, trust_signals, how_to, definitional.
Return JSON.
```

**Problems observed:**
- Model returned a plain JSON array `[{"type": ..., "query": ...}]` instead of a wrapped object — caused a `TypeError` when `data.get("sub_queries")` returned `None`.
- Only returned 7–8 sub-queries, skipping `trust_signals` and `definitional` entirely.
- Occasionally returned `{"queries": [...]}` instead of `{"sub_queries": [...]}` — key name was inconsistent.
- No JSON schema in the prompt meant the model "guessed" the structure.

**What changed:** Needed explicit schema, explicit example output, and a minimum count per type.

---

## Iteration 2 — Schema + Example Added

**Prompt:**
```
You are a search-query decomposition engine. Given a target query, generate 10–15 sub-queries.
Return ONLY a JSON object with this structure:
{"sub_queries": [{"type": "<type>", "query": "<query>"}]}
Types: comparative, feature_specific, use_case, trust_signals, how_to, definitional.
Generate at least 2 of each type.
```

**Problems observed:**
- Wrapped JSON in markdown fences (` ```json ... ``` `) ~30% of the time.
- Still occasionally returned 9 sub-queries (one short of minimum).
- On unusual topics (e.g. "best artisanal cheese for fondue"), the model invented new types like `"recipe"` or `"regional"`.
- Some queries were questions instead of search-engine-style queries ("What is the best...?" instead of "best... for...").

**What changed:**
- Added `response_mime_type="application/json"` to Gemini config — this eliminated markdown fences entirely (native JSON mode).
- Added a concrete example with 12 items (2 per type) — this anchored the minimum count.
- Explicitly told the model type values must be exactly one of the 6 listed — unknown types are now filtered in validation code.
- Added "each sub-query must be a realistic, standalone search query (not a sentence fragment)" to kill question-phrased sub-queries.

---

## Iteration 3 — Final Prompt

**System message:**
```
You are a search-query decomposition engine. Given a target search query, generate 10–15 sub-queries 
that an AI search engine would use to build a comprehensive answer. You MUST produce at least 2 
sub-queries for EACH of these 6 types: comparative, feature_specific, use_case, trust_signals, 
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
```

**What's better:**
- `response_mime_type="application/json"` + the "no markdown" instruction together give 100% clean JSON in testing.
- The concrete 12-item example with a different topic ("project management software") anchors the output format without biasing the topic.
- Minimum count (12) is higher than the required 10 — adds a buffer for any items filtered by the unknown-type validator.
- `temperature=0.4` — low enough for consistent structure, high enough for varied sub-query phrasing.

**Remaining limitations:**
- Very niche or technical queries occasionally produce 2–3 weaker `trust_signals` entries (just appending "reviews 2025" to the main query). This is acceptable for MVP but could be improved with few-shot examples that model what a real `trust_signals` sub-query looks like.
- The prompt doesn't constrain sub-query length — some entries run long (15+ words). A production prompt might add "keep each query under 12 words."
