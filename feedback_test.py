"""Does Relevan's feedback actually improve ranking? A controlled test on WANDS.

20 queries with room to improve (NDCG@10 between 0.1 and 0.6 after the
baseline tune) are paired by score. One query from each pair gets feedback
(treatment), the other gets none (control). We then re-measure both groups,
clean and with one typo, over several days. If feedback works, treatment
queries should improve more than control queries.

Usage (PowerShell, RELEVAN_API_KEY must be a key that can WRITE feedback):
  python feedback_test.py plan        # show the split, no API calls
  python feedback_test.py baseline    # 3 runs of all 40 searches, checks stability
  python feedback_test.py feedback    # send feedback for the 10 treatment queries
  python feedback_test.py measure     # one re-run of all 40 searches (run daily)
  python feedback_test.py report      # treatment vs control table from all runs

Options:
  --as-eval     mark feedback as source="eval" (default: sent as normal usage)
  --rounds N    feedback rounds per treatment query (default 3)
"""
import json, math, os, random, sys, time, warnings
from datetime import datetime, timezone

INDEX = os.environ.get("RELEVAN_INDEX", "wands-bench")
RUNS = "feedback_runs"
QRELS = json.load(open("qrels.json"))
QUERIES = {str(q["query_id"]): q["query"] for q in json.load(open("subset.json"))["queries"]}
TUNED = json.load(open("relevan_results_tuned.json"))["tuned_clean"]


def typo(q):  # identical to compare_engines.py and rerun_tuned.py
    w = q.split(' ')
    i = max(range(len(w)), key=lambda k: (len(w[k]), -k))
    x = w[i]
    if len(x) > 3:
        p = len(x) // 2
        w[i] = x[:p-1] + x[p] + x[p-1] + x[p+1:]
    return ' '.join(w)


def ndcg(ranked, rel, k=10):
    dcg = sum((2 ** rel.get(p, 0) - 1) / math.log2(i + 2) for i, p in enumerate(ranked[:k]))
    ideal = sorted(rel.values(), reverse=True)[:k]
    idcg = sum((2 ** g - 1) / math.log2(i + 2) for i, g in enumerate(ideal))
    return dcg / idcg if idcg else 0.0


def split():
    """20 lowest-scoring queries in 0.1..0.85, paired by score, one of each pair to treatment."""
    pool = sorted((v, k) for k, v in TUNED.items() if 0.1 <= v <= 0.85)[:20]
    rng = random.Random(42)
    treat, ctrl = [], []
    for a, b in zip(pool[0::2], pool[1::2]):
        pair = [a[1], b[1]]
        rng.shuffle(pair)
        treat.append(pair[0]); ctrl.append(pair[1])
    return treat, ctrl


# ---------- Relevan client (official SDK, same one langchain-relevan uses) ----------
_client = _org = None


def client():
    global _client, _org
    if _client is None:
        from relevan import Client
        warnings.filterwarnings("ignore", message=".*beta.*", category=Warning)
        _client = Client(integration="relevan-wands-bench/feedback-test", timeout=60, max_retries=3)
        _org = _client.organizations.list()[0].id
    return _client, _org


def search(text, size=10, attempts=4):
    """Searches are read-only, so retrying a timed-out one is safe."""
    c, o = client()
    for n in range(1, attempts + 1):
        try:
            res = c.search.search(o, INDEX, query=text, size=size)
            break
        except Exception as e:  # network timeouts from slow connections
            if n == attempts:
                raise
            print(f"    timeout on '{text[:30]}' ({type(e).__name__}), retry {n}/{attempts - 1} in 10s")
            time.sleep(10)
    time.sleep(1.1)  # free tier: 60 searches/minute
    return [r.id[1:] for r in res.results][:size], res.search_context.query_id


def send(action, **kw):
    """Feedback is NOT retried (a retry could double-count). A failure is logged and skipped."""
    c, o = client()
    try:
        c.beta.send_feedback(o, INDEX, action_name=action, **kw)
        ok = True
    except Exception as e:
        print(f"    feedback {action} failed ({type(e).__name__}), skipped")
        ok = False
    time.sleep(1.1)
    return ok


def run_all(label):
    treat, ctrl = split()
    out = {"label": label, "at": datetime.now(timezone.utc).isoformat(), "queries": {}}
    for qid in treat + ctrl:
        row = {"group": "treatment" if qid in treat else "control"}
        for kind, text in (("clean", QUERIES[qid]), ("typo", typo(QUERIES[qid]))):
            ids, _ = search(text)
            row[kind] = {"ndcg": round(ndcg(ids, QRELS[qid]), 4), "top10": ids}
        out["queries"][qid] = row
        print(f"  {row['group']:9s} {QUERIES[qid][:34]:34s} clean {row['clean']['ndcg']:.3f}  typo {row['typo']['ndcg']:.3f}")
    os.makedirs(RUNS, exist_ok=True)
    path = f"{RUNS}/{label}_{out['at'][:19].replace(':', '')}.json"
    json.dump(out, open(path, "w"), indent=1)
    print(f"saved {path}")
    return out


def cmd_plan():
    treat, ctrl = split()
    print("pair  treatment (gets feedback)            control (no feedback)")
    for i, (t, c) in enumerate(zip(treat, ctrl), 1):
        print(f"{i:4d}  {QUERIES[t][:30]:30s} {TUNED[t]:.2f}   {QUERIES[c][:30]:30s} {TUNED[c]:.2f}")
    mt = sum(TUNED[q] for q in treat) / 10
    mc = sum(TUNED[q] for q in ctrl) / 10
    print(f"\nmean NDCG@10 after tune: treatment {mt:.3f}, control {mc:.3f}")


def cmd_baseline():
    runs = [run_all(f"baseline{i}") for i in (1, 2, 3)]
    unstable = [q for q in runs[0]["queries"]
                if len({tuple(r["queries"][q]["clean"]["top10"]) for r in runs}) > 1]
    print(f"\nstability: {20 - len(unstable)}/20 queries returned identical top 10 across 3 runs")
    if unstable:
        print("changed:", ", ".join(QUERIES[q] for q in unstable))


def cmd_feedback(rounds, as_eval):
    treat, _ = split()
    log = []
    sent = failed = 0
    for r in range(1, rounds + 1):
        for qid in treat:
            ids, query_id = search(QUERIES[qid], size=20)
            rel = QRELS[qid]
            results = [{"object_id": "p" + p, "grade": rel.get(p, 0), "position": i}
                       for i, p in enumerate(ids)]
            grade = 1 if ndcg(ids, rel) >= 0.5 else 0
            kw = {"source": "eval"} if as_eval else {}
            ok_j = send("search_judgment", query_id=query_id, grade=grade, results=results, **kw)
            clicks = [i for i, p in enumerate(ids) if rel.get(p, 0) == 2][:3]
            ok_c = [send("click", query_id=query_id, object_id="p" + ids[pos], position=pos, **kw)
                    for pos in clicks]
            n_ok = ok_j + sum(ok_c)
            sent += n_ok; failed += 1 + len(clicks) - n_ok
            log.append({"round": r, "qid": qid, "query_id": query_id, "judgment_ok": ok_j,
                        "judged": len(results), "exact_in_top20": sum(rel.get(p, 0) == 2 for p in ids),
                        "clicks": [ids[i] for i, ok in zip(clicks, ok_c) if ok]})
            print(f"  round {r} {QUERIES[qid][:34]:34s} judgment {'ok' if ok_j else 'FAILED'}, "
                  f"clicks {sum(ok_c)}/{len(clicks)}")
    print(f"\nfeedback events accepted: {sent}, failed: {failed}")
    os.makedirs(RUNS, exist_ok=True)
    at = datetime.now(timezone.utc).isoformat()
    json.dump({"at": at, "as_eval": as_eval, "rounds": rounds, "events": log},
              open(f"{RUNS}/feedback_{at[:19].replace(':', '')}.json", "w"), indent=1)
    print(f"\nsent feedback for {len(treat)} queries x {rounds} rounds (source={'eval' if as_eval else 'default'})")


def cmd_report():
    files = sorted(f for f in os.listdir(RUNS) if f.endswith(".json") and not f.startswith("feedback_"))
    runs = [json.load(open(f"{RUNS}/{f}")) for f in files]
    base = [r for r in runs if r["label"].startswith("baseline")]
    later = [r for r in runs if r["label"] == "measure"]
    if not base:
        sys.exit("run baseline first")

    def mean(rs, group, kind):
        vals = [r["queries"][q][kind]["ndcg"] for r in rs for q in r["queries"]
                if r["queries"][q]["group"] == group]
        return sum(vals) / len(vals)

    print(f"{'run':28s} {'treat clean':>11s} {'ctrl clean':>10s} {'treat typo':>10s} {'ctrl typo':>9s}")
    b = {(g, k): mean(base, g, k) for g in ("treatment", "control") for k in ("clean", "typo")}
    print(f"{'baseline (mean of 3)':28s} {b['treatment','clean']:11.3f} {b['control','clean']:10.3f} "
          f"{b['treatment','typo']:10.3f} {b['control','typo']:9.3f}")
    for r in later:
        m = {(g, k): mean([r], g, k) for g in ("treatment", "control") for k in ("clean", "typo")}
        print(f"{'measure ' + r['at'][:16]:28s} {m['treatment','clean']:11.3f} {m['control','clean']:10.3f} "
              f"{m['treatment','typo']:10.3f} {m['control','typo']:9.3f}")
    if later:
        m = {(g, k): mean([later[-1]], g, k) for g in ("treatment", "control") for k in ("clean", "typo")}
        for k in ("clean", "typo"):
            dt = m["treatment", k] - b["treatment", k]
            dc = m["control", k] - b["control", k]
            print(f"\n{k}: treatment {dt:+.3f}, control {dc:+.3f}, feedback effect {dt - dc:+.3f}")


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    cmd = args[0]
    if cmd == "plan":
        cmd_plan()
    elif cmd == "baseline":
        cmd_baseline()
    elif cmd == "feedback":
        n = int(args[args.index("--rounds") + 1]) if "--rounds" in args else 3
        cmd_feedback(n, "--as-eval" in args)
    elif cmd == "measure":
        run_all("measure")
    elif cmd == "report":
        cmd_report()
    else:
        sys.exit(__doc__)