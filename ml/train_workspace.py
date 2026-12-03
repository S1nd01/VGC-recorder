"""Revalidate a real local workspace before training a single-patch policy."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"dataset"))
from build_dataset import read,require
from annotator_core import Workspace
from audit_workspace import audit
from policy import fit,split,evaluate
from quality import baselines,readiness

def train_validated(rows,regulation,version,validation,test):
    rows=[r for r in rows if (r["regulation"],r["game_version"])==(regulation,version)]
    require(rows,"no eligible same-patch rows")
    train,val,tst=split(rows,validation,test)
    counts=fit(train);minimum=5
    raw="".join(json.dumps(r,ensure_ascii=False,allow_nan=False)+"\n" for r in rows).encode("utf-8")
    metrics={name:dict(evaluate(counts,part,minimum),baselines=baselines(counts,part,minimum)) for name,part in (("validation",val),("test",tst))}
    return raw,{"schema_version":1,"kind":"champions_empirical_policy","dataset_sha256":hashlib.sha256(raw).hexdigest(),
                "training_rows":len(train),"train_tournaments":sorted({r["tournament_id"] for r in train}),
                "validation_tournaments":sorted(set(validation)),"test_tournaments":sorted(set(test)),
                "min_support":minimum,"metrics":metrics,"counts":counts,"scope":{"regulation":regulation,"game_version":version},
                "note":"Validated annotation fields, not independent proof of rights or labels."}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("catalog","rows-output","model-output"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--workspace",type=Path,default=ROOT/"dataset/annotations/local")
    p.add_argument("--regulation",required=True);p.add_argument("--version",required=True)
    p.add_argument("--validation",nargs="+",required=True);p.add_argument("--test",nargs="+",required=True)
    a=p.parse_args()
    for path,base in ((a.rows_output,ROOT/"dataset/processed"),(a.model_output,ROOT/"models/local")):
        require(path.resolve().is_relative_to(base.resolve()) and not path.exists(),"new local output required")
    stats,rows=audit(Workspace(a.workspace,read(a.catalog)))
    print(json.dumps(readiness(rows),indent=2))
    raw,model=train_validated(rows,a.regulation.lower(),a.version.lower(),a.validation,a.test)
    encoded=json.dumps(model,ensure_ascii=False,allow_nan=False).encode("utf-8")
    require(len(encoded)<=8_000_000,"model exceeds Android limit")
    a.rows_output.parent.mkdir(parents=True,exist_ok=True);a.model_output.parent.mkdir(parents=True,exist_ok=True)
    with a.rows_output.open("xb") as file:file.write(raw)
    with a.model_output.open("xb") as file:file.write(encoded)
    print(json.dumps(model["metrics"],indent=2))
if __name__=="__main__":main()
