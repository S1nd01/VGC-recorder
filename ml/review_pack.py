"""Bind validated workspace decisions to an exact exported Android report for batch review."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"dataset"))
from build_dataset import require,read,convert_report
from annotator_core import Workspace
from audit_workspace import audit
from prepare_training import token

def pack(raw,rows,game_id,side):
    report=json.loads(raw)
    require(len(raw)<=8_000_000 and report.get("match_id") and side in ("A","B"),"bounded Android report and own side required")
    events=convert_report(report,report["duration_ms"])
    selected=[r for r in rows if r["game_id"]==game_id and r["side"]==side]
    require(selected,"no validated decisions for game/side")
    result=[];used=set()
    for r in selected:
        # Only executed own moves that can be uniquely linked to the local reviewed report.
        if not r["chosen"].startswith("move:"):continue
        matches=[e for e in events if e["reviewed"] and e["report_side"]=="own" and e["type"]=="MOVE"
                 and e["turn"]==r["turn"] and e["species"] and e["move"]
                 and token(e["species"])==r["species"] and "move:"+token(e["move"])==r["chosen"]]
        if len(matches)!=1 or matches[0]["event_id"] in used:continue
        e=matches[0];used.add(e["event_id"])
        result.append(dict(r,event_timestamp_ms=e["timestamp_ms"]))
    require(0<len(result)<=200,"need 1–200 uniquely linked reviewed moves")
    return {"schema_version":1,"kind":"champions_review_pack","match_id":report["match_id"],
            "report_sha256":hashlib.sha256(raw).hexdigest(),"game_id":game_id,"rows":result,
            "note":"Human must confirm same game/side and predecision state; hash only binds report bytes."}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("catalog","report","output"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--workspace",type=Path,default=ROOT/"dataset/annotations/local")
    p.add_argument("--game-id",required=True);p.add_argument("--own-side",choices=["A","B"],required=True)
    a=p.parse_args()
    require(a.output.resolve().is_relative_to(ROOT/"dataset/processed"),"output must be dataset/processed")
    _,rows=audit(Workspace(a.workspace,read(a.catalog)))
    result=pack(a.report.read_bytes(),rows,a.game_id,a.own_side)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf-8") as file:json.dump(result,file,ensure_ascii=False)
    print(f"{len(result['rows'])} linked moves; confirm the same match and side on Android")
if __name__=="__main__":main()
