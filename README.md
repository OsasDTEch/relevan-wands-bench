# relevan-wands-bench

How good is [Relevan](https://relevan.dev) out of the box on real product search?

I loaded 16,102 Wayfair products from the public [WANDS dataset](https://github.com/wayfair/WANDS) into a Relevan index on the free tier, ran 50 real shopping queries, and scored the top 10 results against WANDS human relevance labels (Exact = 2, Partial = 1, Irrelevant = 0). The metric is NDCG@10, from 0 to 1, higher is better.

## Results

| Setup | Relevan | BM25 baseline (same fields) |
|---|---|---|
| name, class, category, description | **0.599** | 0.577 |
| + product features (colour, style, size) | 0.598 | 0.599 |

**Update 30 Nov 2026:** Relevan applied a baseline tune to this index. Re-run on the same 50 queries: clean 0.598 → 0.623, with a typo 0.505 → 0.548. Details in [TUNED.md](TUNED.md).

**Update 4 Dec 2026:** Controlled test of Relevan's feedback loop: 105 feedback events accepted, no ranking change after 34 hours. Details in [FEEDBACK_TEST.md](FEEDBACK_TEST.md).

- With no tuning at all, Relevan beats a plain BM25 baseline by about 4% on the four text fields, winning 25 queries and losing 20.
- Adding the product features field helped colour and style queries ("turquoise chair" 0.15 to 0.21, "drum picture" 0.00 to 0.14, "feather wall art" 0.63 to 0.79) but hurt others ("beds that have leds" 0.46 to 0.11, "low profile loveseat recliner" 0.53 to 0.30). The features text is full of dimensions and spec noise, so treating it with the same weight as the product name costs as much as it gains.
- Hardest queries for both systems: style and colour intent ("70s inspired furniture", "teal chair"). Relevan copes well with messy typed queries: "desk for kids tjat ate 10 year old" scores 0.75, rising to 0.87 with features.

## Notes

- Relevan's docs say feedback grades do not change ranking yet, so this measures the ranking as shipped. All 50 human-labelled judgments were sent back as `search_judgment` feedback with `source: "eval"`, so the data is there when learning switches on.
- Next experiment: per-field weighting, and a cleaned features field (colour and style only).

## Head to head

| Engine | Clean | With a typo |
|---|---|---|
| Relevan | **0.598** | 0.505 |
| Meilisearch | 0.580 | **0.555** |
| BM25 (rank_bm25) | 0.593 | 0.389 |

Relevan ranks best, Meilisearch survives typos best. Details in [COMPARISON.md](COMPARISON.md).

## Stress test

See [FINDINGS.md](FINDINGS.md): typos, odd inputs, feedback validation, filters, paging and latency.

## Rerun it

```
export RELEVAN_API_KEY=relevan_write_...
python relevan_bench.py load
python relevan_bench.py search
python bm25_baseline.py            # baseline, needs pandas + rank_bm25 and the WANDS csv files in data/
python bm25_baseline.py features
```

The 50 query ids are fixed in `relevan_bench.py`, chosen at random (seed 42) from WANDS queries with 5 to 60 exact matches. The corpus is every product labelled for those queries.

Built by Wisdom Omons. Not affiliated with Relevan.
