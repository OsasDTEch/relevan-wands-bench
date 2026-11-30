"""Re-run the WANDS benchmark after David's baseline tune.

Same 50 queries, same labels, same NDCG@10, same typo rule as COMPARISON.md.
Does not touch relevan_results.json. Writes relevan_results_tuned.json.

Usage (PowerShell):
  $env:RELEVAN_API_KEY = "..."
  python rerun_tuned.py
"""
import json, time
from relevan_bench import call, org, wands, ndcg, INDEX

BASE_CLEAN = 0.598   # run2_with_features, before tune
BASE_TYPO = 0.505    # same index, one typo per query, before tune


def typo(q):  # identical to compare_engines.py
    w = q.split(' ')
    i = max(range(len(w)), key=lambda k: (len(w[k]), -k))
    x = w[i]
    if len(x) > 3:
        p = len(x) // 2
        w[i] = x[:p-1] + x[p] + x[p-1] + x[p+1:]
    return ' '.join(w)


def run(o, queries, qrels, perturb):
    out = {}
    for n, (qid, text) in enumerate(queries, 1):
        q = typo(text) if perturb else text
        res = call("POST", f"/v1/{o}/indexes/{INDEX}/search", {"query": q, "size": 10})
        out[qid] = round(ndcg([r["id"][1:] for r in res["results"]], qrels[qid]), 4)
        print(f"  {'typo ' if perturb else 'clean'} {n:2d}/50  {q[:40]:40s} {out[qid]:.3f}")
        time.sleep(1.1)  # free tier: 60 searches/minute
    return out


def mean(d):
    return sum(d.values()) / len(d)


if __name__ == "__main__":
    o = org()
    queries, qrels = wands()
    clean = run(o, queries, qrels, False)
    typod = run(o, queries, qrels, True)

    old = json.load(open("relevan_results.json"))["run2_with_features"]
    up = sum(clean[q] > old[q] + 0.001 for q in clean)
    down = sum(clean[q] < old[q] - 0.001 for q in clean)

    json.dump({"tuned_clean": clean, "tuned_typo": typod,
               "note": "after David's baseline tune, 30 Nov 2026; index also received some source=eval feedback from langchain-relevan tests"},
              open("relevan_results_tuned.json", "w"), indent=1)

    c, t = mean(clean), mean(typod)
    print("\n=== RESULT ===")
    print(f"clean NDCG@10: {BASE_CLEAN:.3f} -> {c:.3f}  ({(c - BASE_CLEAN) / BASE_CLEAN:+.1%})")
    print(f"typo  NDCG@10: {BASE_TYPO:.3f} -> {t:.3f}  ({(t - BASE_TYPO) / BASE_TYPO:+.1%})")
    print(f"typo drop now: {(c - t) / c:.1%} (was 15.6%)")
    print(f"clean queries better: {up}, worse: {down}, same: {50 - up - down}")
    print("meilisearch for reference: clean 0.580, typo 0.555")
