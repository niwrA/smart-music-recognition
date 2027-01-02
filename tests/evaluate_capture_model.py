"""Reproducible, original generated held-out symbol-shape comparison.

Run: PYTHONPATH=src:tests python tests/evaluate_capture_model.py
Not an end-to-end OCR benchmark. Locations, geometry and a separate ink anchor
are supplied to both methods.
"""
import json
from test_capture_model import compare

def run():
    rows=[]
    for seed,spacing,blur in ((71,3.5,.8),(72,4.5,.65),(73,4.5,1.1),(74,6,.8),(75,8,.35),(76,12,.25)):
        p,labels=compare(seed,spacing,blur)
        row={"seed":seed,"spacing":spacing,"blur":blur,"cases":len(labels),"capture_models":len(p.models)}
        for name,index in (("binary",1),("forward",2)):
            row[name]={"correct":sum(t[0]==t[index] for t in labels),
                       "wrong":sum(t[index] is not None and t[0]!=t[index] for t in labels),
                       "unresolved":sum(t[index] is None for t in labels)}
        rows.append(row)
        print(json.dumps(row),flush=True)
    total={k:{m:sum(r[k][m] for r in rows) for m in ("correct","wrong","unresolved")} for k in ("binary","forward")}
    print(json.dumps({"total":sum(r["cases"] for r in rows),**total}))
if __name__=="__main__":run()
