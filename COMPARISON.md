# Relevan vs Meilisearch vs BM25 on WANDS

Same 16,102 products, same 50 queries, same human labels, same metric (NDCG@10). Every engine indexes the same fields: name, product class, category, description (first 600 chars) and product features (first 800 chars). "With a typo" swaps two adjacent letters in the longest word of each query, e.g. "driftwood mirror" becomes "dritfwood mirror".

| Engine | Clean queries | With a typo | Drop |
|---|---|---|---|
| **Relevan** (managed, free tier, no tuning) | **0.598** | 0.505 | 16% |
| **Meilisearch** 1.12 (default settings) | 0.580 | **0.555** | 4% |
| BM25, rank_bm25 (Python) | 0.593 | 0.389 | 35% |
| BM25, Tantivy (Quickwit's engine, default parser) | 0.526 | 0.360 | 32% |

## What it says

- **Relevan ranks best on clean queries**, slightly ahead of tuned-free BM25 and Meilisearch.
- **Meilisearch wins as soon as people mistype.** Its built-in typo tolerance loses only 4%, so on typo'd queries it beats Relevan by about 10%.
- **Relevan is partly typo tolerant already.** It loses 16% where pure BM25 loses a third, so some fuzziness exists, but not enough to keep its lead.
- The obvious combination for Relevan: keep its ranking, add Meilisearch-style typo tolerance on the name field. On this data that would put it first on both columns.

## Rerun

```
./meilisearch --db-path ./meili.ms --http-addr 127.0.0.1:7700 --no-analytics &
pip install meilisearch tantivy rank_bm25 pandas
python compare_engines.py     # needs subset.json, qrels.json and the WANDS csv files in data/
```

Relevan numbers come from `relevan_bench.py` and the stress test in [FINDINGS.md](FINDINGS.md), using the identical typo rule.
