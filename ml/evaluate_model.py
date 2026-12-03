"""Reproduce the fixed held-out metrics on the exact prepared dataset."""
import argparse
import hashlib
import json
from pathlib import Path
from policy import fit,evaluate,split

def verify(model,raw):
    if model.get("schema_version")!=1 or model.get("kind")!="champions_empirical_policy":
        raise ValueError("unknown model")
    if hashlib.sha256(raw).hexdigest()!=model["dataset_sha256"]:
        raise ValueError("dataset hash mismatch")
    rows=[json.loads(line) for line in raw.splitlines() if line.strip()]
    tr,val,test=split(rows,model["validation_tournaments"],model["test_tournaments"])
    counts=fit(tr)
    if counts!=model["counts"] or len(tr)!=model["training_rows"]:
        raise ValueError("model does not match training partition")
    minimum=model["min_support"]
    if type(minimum) is not int or minimum<5:raise ValueError("invalid support")
    return {"validation":evaluate(counts,val,minimum),"test":evaluate(counts,test,minimum),
            "test_by_patch":{k:evaluate(counts,[r for r in test if r["regulation"]+"|"+r["game_version"]==k],minimum)
            for k in sorted({r["regulation"]+"|"+r["game_version"] for r in test})}}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model",type=Path,required=True);p.add_argument("--rows",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(verify(json.loads(a.model.read_text(encoding="utf-8")),a.rows.read_bytes()),indent=2))
if __name__=="__main__":main()
