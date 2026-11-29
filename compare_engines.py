"""Run the same WANDS benchmark through Meilisearch and Tantivy, plus typo-perturbed queries."""
import json, math, time, re, sys
import pandas as pd

sub = json.load(open('subset.json'))
qrels = {int(k): {int(a): b for a, b in v.items()} for k, v in json.load(open('qrels.json')).items()}
P = pd.read_csv('data/product.csv', sep='\t')
P = P[P.product_id.isin(sub['ids'])].reset_index(drop=True)
QUERIES = [(q['query_id'], q['query']) for q in sub['queries']]

def typo(q):  # same perturbation as the Relevan stress test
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

def docs(with_features):
    out = []
    for _, r in P.iterrows():
        d = {'id': int(r.product_id), 'name': str(r.product_name), 'product_class': str(r.product_class),
             'category': str(r['category hierarchy']), 'description': str(r.product_description)[:600]}
        if with_features:
            d['features'] = str(r.product_features).replace('|', ' ; ').replace(':', ': ')[:800]
        out.append(d)
    return out

def score(search):
    res = {}
    for qid, q in QUERIES:
        res[qid] = {'clean': ndcg(search(q), qrels[qid]), 'typo': ndcg(search(typo(q)), qrels[qid])}
    m = lambda key: sum(v[key] for v in res.values()) / len(res)
    return res, m('clean'), m('typo')

# ---------- Meilisearch ----------
import meilisearch
mc = meilisearch.Client('http://127.0.0.1:7700')
def meili(with_features):
    name = 'wands_f' if with_features else 'wands'
    idx = mc.index(name)
    attrs = ['name', 'product_class', 'category', 'description'] + (['features'] if with_features else [])
    t = mc.create_index(name, {'primaryKey': 'id'}); mc.wait_for_task(t.task_uid, timeout_in_ms=120000)
    t = idx.update_searchable_attributes(attrs); mc.wait_for_task(t.task_uid, timeout_in_ms=120000)
    t = idx.add_documents(docs(with_features)); mc.wait_for_task(t.task_uid, timeout_in_ms=600000, interval_in_ms=1000)
    return lambda q: [h['id'] for h in idx.search(q, {'limit': 10})['hits']]

# ---------- Tantivy (BM25) ----------
import tantivy
def tant(with_features):
    sb = tantivy.SchemaBuilder()
    fields = ['name', 'product_class', 'category', 'description'] + (['features'] if with_features else [])
    for f in fields: sb.add_text_field(f, stored=False)
    sb.add_integer_field('id', stored=True, indexed=True)
    schema = sb.build(); ix = tantivy.Index(schema); w = ix.writer()
    for d in docs(with_features):
        w.add_document(tantivy.Document(**{k: (v if k != 'id' else v) for k, v in d.items()}))
    w.commit(); ix.reload(); s = ix.searcher()
    def run(q):
        q = re.sub(r'[^a-z0-9 ]', ' ', q.lower()).strip() or 'x'
        query = ix.parse_query(q, fields)
        return [s.doc(a)['id'][0] for _, a in s.search(query, 10).hits]
    return run

out = {}
for label, f in [('meilisearch', meili), ('tantivy_bm25', tant)]:
    for wf in (False, True):
        key = f"{label}{'_features' if wf else ''}"
        t0 = time.time(); fn = f(wf)
        per, clean, ty = score(fn)
        out[key] = {'clean': round(clean, 4), 'typo': round(ty, 4), 'per_query': per}
        print(f"{key:28s} clean {clean:.4f}  typo {ty:.4f}  ({time.time()-t0:.0f}s)", flush=True)
json.dump(out, open('engine_results.json', 'w'), indent=1)
