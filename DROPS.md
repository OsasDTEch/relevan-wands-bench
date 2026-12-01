# Why some queries dropped after the tune

After the baseline tune, 17 of the 50 queries scored lower than before. Most of the drops are small (0.05 or less). Only four lost more than 0.10:

| Query | Before | After |
|---|---|---|
| low profile loveseat recliner | 0.30 | 0.13 |
| body pillow and case | 0.60 | 0.44 |
| drum picture | 0.14 | 0.00 |
| desk for kids tjat ate 10 year old | 0.87 | 0.75 |

The table below summarises what each losing query returns now.

| Query | What ranks in the top 10 now | Pattern |
|---|---|---|
| low profile loveseat recliner | 6 single-seat "standard recliner" chairs, 3 loveseats | product type lost ("loveseat") |
| drum picture | 10 of 10 are picture frames, all labelled irrelevant | product type lost (drum wall art) |
| teal chair | teal rugs and nightstands, plus "bruges **teak** patio chair" at #6 and #10 | fuzzy match on a short word (teal → teak), and product type lost |
| foutains with brick look | brick-look wall tiles at #1 to #5 | the typo'd product word loses to the modifier |
| cake plates with tops | "wall plate" electrical covers and cake knife sets | product type lost |
| beach blue headboard | "beach chair" at #2 | modifier word matched outside the product type |
| barstool patio sets | barstool cushion set and patio covers at #1 and #2 | accessories outrank the product |
| body pillow and case | pillow cases and pillows separately, not pillow-and-case sets | compound intent split |
| wishbone chair | top 3 correct, then massage, beach and office chairs | generic "chair" fills the tail |

## The pattern
The tune seems to make descriptive words (colour, style, material) and fuzzy matches count for more, without requiring the result to be the right **kind of product**. So a teal rug or a teak chair can outrank a teal chair, and a picture frame can outrank drum wall art.

## Two concrete ideas
1. **Don't apply fuzzy matching to short words.** "teal" and "teak" are one letter apart. Meilisearch's default is a good reference: no typos allowed for words under 5 letters, 1 typo from 5 letters, 2 typos from 9.
2. **Reward matches on the product type.** Give extra weight when the query's main noun ("chair", "loveseat", "headboard", "fountain") appears in `name` or `product_class`, so descriptive words can rerank within the right product type but can't replace it.

## Caveats
- The tuned rankings are recorded, but the pre-tune rankings were not (only their scores). So this explains what is wrong now, not exactly what moved.
- Products in the top 10 that have no label for a query count as 0, which is the standard NDCG rule. Six of the ten "loveseat recliner" results are unlabelled single recliners. Those are genuinely wrong for the query, but unlabelled results can make any score look worse than it is.
- With 50 queries, drops under about 0.05 are within noise.
