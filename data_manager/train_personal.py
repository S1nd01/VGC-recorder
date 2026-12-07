"""Revalidate archive annotations and train same-patch models on separate sessions."""
import argparse,sys,hashlib
from pathlib import Path
from contextlib import closing
from archive import LOCAL,connect,require,decode,encode,MAX_JSON
from personal_dataset import validate
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"ml"))
from train_workspace import train_validated
from policy import split
import neural_policy

def train(rows,reg,patch,val,test,epochs=15,source_kind="personal"):
    require(source_kind in ("personal","analyst_json"),"unsupported training source")
    prefix="personal-" if source_kind=="personal" else "analyst-json-"
    selected=[r for r in rows if (r["regulation"],r["game_version"])==(reg,patch)]
    tr,va,te=split(selected,val,test)
    raw,empirical=train_validated(selected,reg,patch,val,test)
    empirical["source_kind"]=source_kind;empirical["split_unit"]="recording_session"
    net,loss=neural_policy.fit(tr,epochs)
    neural={"schema_version":1,"kind":"champions_personal_mlp","source_kind":source_kind,"scope":{"regulation":reg,"game_version":patch},
            "dataset_sha256":hashlib.sha256(raw).hexdigest(),"training_rows":len(tr),"split_unit":"recording_session",
            "train_sessions":sorted({r["session_id"] for r in tr}),"validation_sessions":[v.removeprefix(prefix) for v in val],"test_sessions":[v.removeprefix(prefix) for v in test],
            "architecture":{"hashed_features":neural_policy.D,"hidden":neural_policy.H,"activation":"tanh"},
            "parameters":net,"training_settings":{"epochs":epochs,"lr":.03,"seed":42},"training_loss":loss,"metrics":{"validation":neural_policy.evaluate(net,va),"test":neural_policy.evaluate(net,te)},
            "note":"Experimental imitation model; not win probabilities or expert coaching."}
    return raw,empirical,neural
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--db",type=Path,default=LOCAL/"vgc.sqlite3")
    p.add_argument("--annotations",type=Path,required=True);p.add_argument("--regulation",required=True);p.add_argument("--patch",required=True)
    p.add_argument("--validation",nargs="+",required=True);p.add_argument("--test",nargs="+",required=True)
    p.add_argument("--output",type=Path,required=True);p.add_argument("--epochs",type=int,default=15);a=p.parse_args()
    require(a.db.is_file() and a.annotations.stat().st_size<=MAX_JSON,"existing DB and bounded annotations required")
    require(a.output.resolve().is_relative_to(LOCAL.resolve()) and not a.output.exists(),"new local directory required")
    with closing(connect(a.db)) as db:rows=validate(db,decode(a.annotations.read_bytes()))
    raw,emp,net=train(rows,a.regulation.lower(),a.patch.lower(),["personal-"+v for v in a.validation],["personal-"+v for v in a.test],a.epochs)
    require(len(encode(emp).encode())<=MAX_JSON,"empirical model too large for Android")
    a.output.mkdir(parents=True,exist_ok=False)
    (a.output/"rows.jsonl").write_bytes(raw)
    for name,obj in (("policy.json",emp),("neural.json",net)):
        (a.output/name).write_text(encode(obj),encoding="utf-8")
    print(encode({"empirical":emp["metrics"],"neural":net["metrics"]}))
if __name__=="__main__":main()
