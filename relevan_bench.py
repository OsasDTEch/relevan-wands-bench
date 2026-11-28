"""Benchmark a Relevan index on the WANDS product search dataset (NDCG@10).

Usage:
  export RELEVAN_API_KEY=relevan_write_...
  python relevan_bench.py load      # create index, mapping, upload ~16k products
  python relevan_bench.py search    # run the 50 queries, score NDCG@10
"""
import csv, io, json, math, os, sys, time, urllib.request

API = "https://api.relevan.dev"
KEY = os.environ["RELEVAN_API_KEY"]
INDEX = os.environ.get("RELEVAN_INDEX", "wands-bench")
WANDS = "https://raw.githubusercontent.com/wayfair/WANDS/main/dataset/"
QUERIES = [1, 7, 8, 10, 12, 14, 17, 18, 20, 35, 41, 45, 46, 59, 62, 65, 86, 93, 107, 129,
           132, 135, 147, 152, 161, 162, 163, 166, 169, 177, 189, 197, 198, 215, 248, 277,
           289, 298, 312, 314, 335, 349, 357, 384, 401, 408, 409, 435, 470, 472]
GRADE = {"Exact": 2, "Partial": 1, "Irrelevant": 0}


def call(method, path, body=None):
    req = urllib.request.Request(API + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"x-api-key": KEY, "content-type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read() or b"null")


def tsv(name):
    raw = urllib.request.urlopen(WANDS + name).read().decode()
    csv.field_size_limit(10**8)
    return list(csv.reader(io.StringIO(raw), delimiter="\t", quoting=csv.QUOTE_NONE))[1:]


def wands():
    qs = set(map(str, QUERIES))
    labels = [r for r in tsv("label.csv") if r[1] in qs]
    qrels = {}
    for _, q, p, l in labels:
        qrels.setdefault(q, {})[p] = GRADE[l.strip()]
    queries = [(r[0], r[1]) for r in tsv("query.csv") if r[0] in qs]
    return queries, qrels


def ndcg(ranked, rel, k=10):
    dcg = sum((2 ** rel.get(p, 0) - 1) / math.log2(i + 2) for i, p in enumerate(ranked[:k]))
    ideal = sorted(rel.values(), reverse=True)[:k]
    idcg = sum((2 ** g - 1) / math.log2(i + 2) for i, g in enumerate(ideal))
    return dcg / idcg if idcg else 0.0


def org():
    return call("GET", "/v1/organizations")[0]["id"]


def load():
    o = org()
    _, qrels = wands()
    ids = {p for r in qrels.values() for p in r}
    docs = []
    for r in tsv("product.csv"):
        if r[0] in ids:
            docs.append({"id": "p" + r[0], "content": {
                "name": r[1], "product_class": r[2], "category": r[3],
                "description": r[4][:600],
                "features": r[5].replace("|", " ; ").replace(":", ": ")[:800]}})
    call("POST", f"/v1/{o}/indexes", {"name": INDEX})
    m = call("POST", f"/v1/{o}/indexes/{INDEX}/mappings", {"language": "english", "fields": {
        "name": {"use": ["searchable", "highlightable"], "kind": "text"},
        "product_class": {"use": ["searchable", "filterable"], "kind": "text"},
        "category": {"use": ["searchable"], "kind": "text"},
        "description": {"use": ["searchable"], "kind": "text"},
        "features": {"use": ["searchable"], "kind": "text"}}})
    while call("GET", f"/v1/{o}/indexes/{INDEX}/mappings/{m['id']}")["deployment"]["status"] != "succeeded":
        time.sleep(10)
    for i in range(0, len(docs), 500):
        call("POST", f"/v1/{o}/indexes/{INDEX}/documents/_bulk", {"documents": docs[i:i + 500]})
    print(f"loaded {len(docs)} products into {INDEX}")


def search():
    o = org()
    queries, qrels = wands()
    scores = {}
    for qid, text in queries:
        res = call("POST", f"/v1/{o}/indexes/{INDEX}/search", {"query": text, "size": 10})
        scores[qid] = ndcg([r["id"][1:] for r in res["results"]], qrels[qid])
        time.sleep(1.1)  # free tier: 60 searches/minute
    json.dump(scores, open("relevan_results.json", "w"), indent=1)
    print(f"Relevan mean NDCG@10 over {len(scores)} queries: {sum(scores.values()) / len(scores):.4f}")


if __name__ == "__main__":
    {"load": load, "search": search}[sys.argv[1]]()
