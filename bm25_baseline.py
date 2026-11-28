import sys
WITHF=len(sys.argv)>1
import pandas as pd, json, re, math
from rank_bm25 import BM25Okapi
sub=json.load(open('subset.json')); qrels={int(k):{int(a):b for a,b in v.items()} for k,v in json.load(open('qrels.json')).items()}
P=pd.read_csv('data/product.csv',sep='\t'); P=P[P.product_id.isin(sub['ids'])].reset_index(drop=True)
FEAT=lambda r: (str(r.product_features).replace("|"," ").replace(":"," ")[:800] if WITHF else "")
tok=lambda s: re.findall(r'[a-z0-9]+',str(s).lower())
docs=[tok(f"{r.product_name} {r.product_class} {r['category hierarchy']} {str(r.product_description)[:600]} {FEAT(r)}") for _,r in P.iterrows()]
bm=BM25Okapi(docs); pids=P.product_id.tolist()
def ndcg(ranked,rel,k=10):
    dcg=sum((2**rel.get(p,0)-1)/math.log2(i+2) for i,p in enumerate(ranked[:k]))
    ideal=sorted(rel.values(),reverse=True)[:k]; idcg=sum((2**g-1)/math.log2(i+2) for i,g in enumerate(ideal))
    return dcg/idcg if idcg else 0
res={}
for q in sub['queries']:
    s=bm.get_scores(tok(q['query'])); top=sorted(range(len(s)),key=lambda i:-s[i])[:10]
    res[q['query_id']]=[pids[i] for i in top]
scores={q:ndcg(r,qrels[int(q)]) for q,r in res.items()}
json.dump({'per_query':scores,'top':res},open('bm25_results'+('_features' if WITHF else '')+'.json','w'))
print('BM25 mean NDCG@10:',round(sum(scores.values())/len(scores),4))
