"""Train only from an explicitly prepared local dataset; export portable JSON."""
import argparse
import hashlib
import json
from pathlib import Path
from policy import fit, evaluate, split

ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--rows",type=Path,required=True)
    p.add_argument("--validation",nargs="+",required=True)
    p.add_argument("--test",nargs="+",required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if not a.rows.resolve().is_relative_to(ROOT/"dataset/processed"):
        p.error("use prepared local dataset/processed rows")
    if not a.output.resolve().is_relative_to(ROOT/"models/local"):
        p.error("output must be inside models/local")
    raw=a.rows.read_bytes()
    rows=[json.loads(line) for line in raw.splitlines() if line.strip()]
    train,val,test=split(rows,a.validation,a.test)
    counts=fit(train)
    # Fixed before test evaluation; never tune on test.
    minimum=5
    model={"schema_version":1,"kind":"champions_empirical_policy","min_support":minimum,
           "dataset_sha256":hashlib.sha256(raw).hexdigest(),
           "training_rows":len(train),"train_tournaments":sorted({r["tournament_id"] for r in train}),
           "validation_tournaments":sorted(set(a.validation)),"test_tournaments":sorted(set(a.test)),
           "metrics":{"validation":evaluate(counts,val,minimum),"test":evaluate(counts,test,minimum)},
           "counts":counts}
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf-8") as file:
        json.dump(model,file,ensure_ascii=False,allow_nan=False)
    print(json.dumps(model["metrics"],indent=2))
if __name__=="__main__":
    main()
