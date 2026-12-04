# Does feedback change Relevan's ranking? A controlled test on WANDS

Relevan's pitch is search that learns: your app or agent reports which results helped, and Relevan uses that feedback to improve the ranking for your index. This is a controlled outside test of that loop on the `wands-bench` index (16,102 WANDS products, after Relevan's baseline tune on 30 Nov 2026).

## Setup

- **Queries.** I took the 20 lowest-scoring WANDS queries that still had room to improve (NDCG@10 between 0.1 and 0.6 after the tune), sorted them by score and paired neighbours. A fixed random seed sent one query of each pair to the treatment group and the other to control.
  - Treatment (10 queries) gets feedback; control (10 queries) gets none.
  - Both groups start level: mean NDCG@10 is 0.376 for treatment and 0.364 for control.
  - Near-twins land in opposite groups. For example, "turquoise chair" gets feedback and "teal chair" does not.
- **Measurement.** Every run searches all 20 queries twice: once as written, and once with one swapped letter in the longest word (the same typo rule as [COMPARISON.md](COMPARISON.md)). Each run scores NDCG@10 against the WANDS human labels.
- **Baseline.** Three runs, about 90 seconds apart. **20 of 20 queries returned an identical top 10 in all three runs**, so the rankings are deterministic and any later change would be real.
- **Feedback** (sent 2 Dec 2026, about 21:45 UTC), for the 10 treatment queries only, repeated over 3 rounds:
  - a `search_judgment` grading every result in the top 20 against the WANDS labels (Exact 2, Partial 1, Irrelevant 0)
  - a `click` on up to 3 Exact matches in each top 20
  - **105 events in total, 105 accepted, 0 failed**
  - sent as normal usage, not marked `source="eval"`, in case eval-tagged events are excluded from learning
- **Re-measurement** at roughly 10 minutes, 17 hours and 34 hours after the feedback.

## Result

| Run | Treatment, clean | Control, clean | Treatment, typo | Control, typo |
|---|---|---|---|---|
| Baseline (mean of 3) | 0.376 | 0.364 | 0.262 | 0.344 |
| +10 min | 0.376 | 0.364 | 0.262 | 0.344 |
| +17 h | 0.376 | 0.364 | 0.262 | 0.344 |
| +34 h | 0.376 | 0.364 | 0.262 | 0.344 |

**No ranking moved.** Every top 10, for every query in both groups, is identical to the baseline. The feedback effect, measured as the treatment change minus the control change, is 0.000 for both clean and typo queries.

## What this does and does not show

- The feedback API works end to end: every event was accepted, and nothing broke or drifted.
- Within 34 hours, the feedback did not change ranking on this index. Feedback is not applied online; a ranking change would need a separate training step.
- This does **not** show that Relevan's learning loop doesn't work. The most likely explanation is that training runs as its own step: on a schedule, on paid tiers, or triggered by Relevan. If a training run happens on this index, the same script measures the before and after directly.

## Reproduce

```
python feedback_test.py plan       # the split, no API calls
python feedback_test.py baseline   # 3 runs + stability check
python feedback_test.py feedback   # 10 queries x 3 rounds (needs a write key)
python feedback_test.py measure    # one re-run, repeat over time
python feedback_test.py report     # treatment vs control table
```

The script uses the official `relevan` Python SDK. It retries searches that time out (searches are read-only), but never retries feedback, so no event can be counted twice. Raw runs are in `feedback_runs/`.