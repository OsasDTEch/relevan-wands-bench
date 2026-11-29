# Stress test findings: Relevan (free tier), 28 Nov 2026

Index: `wands-bench`, 16,102 WANDS products. 184 timed searches plus feedback and document calls, run from a browser in Lagos. Baseline quality for the 50 benchmark queries: NDCG@10 = 0.598.

## What broke or degraded

| # | Finding | Evidence | Why it matters |
|---|---|---|---|
| 1 | **Limited typo tolerance** | One swapped letter in the longest word drops mean NDCG@10 from 0.598 to 0.505 (about 16%). Three queries fall to zero, e.g. "candaian" (canadian) 1.00 to 0.00, "lovseeat recliner" 0.30 to 0.00, "heabdoard" 0.47 to 0.05. | Real shoppers and agents mistype. Relevan degrades less than pure BM25 (35% drop) but much more than Meilisearch (4% drop), see [COMPARISON.md](COMPARISON.md). Stronger fuzzy matching is the single biggest quality win available. |
| 2 | **Feedback accepts data it should reject** | A second `search_judgment` on the same `queryId` returned 202 (docs say 409). A made-up `queryId` returned 202. A click on a document that was not in the results returned 202. | Once grades start training the ranker, unvalidated feedback lets bad or replayed events pollute it. |
| 3 | **WAF blocks some queries with an HTML page** | Query `<script>alert(1)</script> chair` returned 403 with an nginx HTML body, not JSON. | Clients that parse JSON crash on this. Worth returning a JSON error so callers can handle it. |
| 4 | **Operators and negation are treated as words** | "chair AND (table OR bed) NOT sofa" returned sofas first. "chair without arms" returned wingback chairs, which have arms. | Agents often phrase constraints this way. Worth documenting, or parsing simple negation. |
| 5 | **Raw validation dumps** | Empty query returned 400 with a raw ZodError payload. A whitespace-only query returned 200 with 0 results. | Inconsistent, and the Zod dump is hard for an agent to act on. The autocomplete error, by contrast, was clear and actionable. |
| 6 | **No cross-language matching** | "silla de oficina" (office chair) returned fleur-de-lis items, matched on "de". | Expected for an English mapping, but a stop-word on "de" would avoid confident junk. |
| 7 | **PUT does not create** | `PUT /documents/{id}` on a new id returned 404. | Fine if intended, but upsert is a common expectation. |

## What held up well

- Case, extra spaces and punctuation ("  SALON   CHAIR!!! ?"): no change at all (0.598).
- Singular and plural swaps: 0.597, effectively no change.
- Filters: `product_class = Bar Stools` returned only bar stools.
- Pagination: pages 1 and 2 never overlap, and together equal a single size-20 call.
- Determinism: the same query twice returned the same ranking.
- Limits enforced cleanly with 400s: size 0, size 101, negative size, from 501, wrong types, unknown filter field, unknown mode.
- Emoji and accented text handled without errors.
- Latency from Lagos, including network: p50 334 ms, p95 775 ms, max 1.96 s over 184 searches.

## Suggested next steps for Relevan

1. Fuzzy matching on name and category fields (fixes finding 1).
2. Validate `queryId` and enforce one `search_judgment` per query in the feedback endpoint (finding 2).
3. Return JSON from the WAF and normalise validation errors (findings 3 and 5).
4. Per-field weights so noisy fields such as product specs can be indexed without hurting name matches (from the main benchmark).
