# After Relevan's baseline tune (30 Nov 2026)

On 30 Nov 2026 David Tippett (Relevan) applied a baseline tune to the `wands-bench` index. Tuning is normally off on the free tier. I then re-ran the benchmark with nothing else changed:

- the same 50 queries
- the same human labels
- the same metric (NDCG@10)
- the same one-typo rule as [COMPARISON.md](COMPARISON.md)

| | Before tune | After tune | Change |
|---|---|---|---|
| Clean queries | 0.598 | **0.623** | +4.1% |
| With one typo | 0.505 | **0.548** | +8.5% |
| Drop caused by the typo | 16% | **12%** | |

For reference, Meilisearch 1.12 with default settings scored 0.580 on clean queries and 0.555 with a typo.

## What changed
- **Clean queries:** Relevan's lead over Meilisearch grew from 3% to 7%.
- **Typos:** Meilisearch's advantage shrank from about 10% to about 1%.
- **"candaian" (a typo of "canadian"):** went from 0.00 to 1.00. This was the worst failure in the stress test.
- **Biggest single gain:** "beds that have leds" went from 0.11 to 0.50. This was the query that the product features field used to hurt.
- **Not every query improved.** 25 got better, 17 got worse and 8 stayed the same.
  - "low profile loveseat recliner": 0.30 to 0.13
  - "drum picture": 0.14 to 0.00
  - "body pillow and case": 0.60 to 0.44

## Caveats
- 50 queries is a small sample. Treat changes of a few percent as directional, not settled.
- Before this re-run, the index received some `source="eval"` feedback events from the [langchain-relevan](https://github.com/OsasDTEch/langchain-relevan) integration tests. So the index is not perfectly untouched since the first run.

## Files
- `relevan_results_tuned.json`: the NDCG@10 score for each query, clean and with a typo.
- `rerun_tuned.py`: reproduces both runs and prints the before and after. Run it with `RELEVAN_API_KEY` set; it takes about 2 minutes on the free tier.
