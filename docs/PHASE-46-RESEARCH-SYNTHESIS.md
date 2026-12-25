# Phase 46 — Research Synthesis and Citations

The research workspace produces a deterministic evidence report from public pages fetched during Phase 45.

## API
POST `/v1/research/{research_id}/synthesize`

The endpoint returns:
- `supported_excerpts` when relevant passages are extracted from fetched pages.
- `insufficient_evidence` when no verified excerpt matches the research question.

Each finding contains a stable [S{id}] citation, source record ID, title, URL, content SHA-256 and fetch timestamp. Manually supplied references are excluded unless the server itself fetched the page under the Phase 45 allowlist.

## Storage and freshness
Reports are encrypted at rest, device/workspace scoped and limited to the latest 20 per workspace. Each report stores a source snapshot hash. The research detail endpoint compares the hash with the current sources and flags an older report as stale after sources are added or removed.

## Limits
Selection is based on normalized keyword overlap and sentence extraction. It does not establish causation, prove a claim, or independently verify source truth, quality or freshness. The result includes these limitations and does not turn missing evidence into a made-up answer.
