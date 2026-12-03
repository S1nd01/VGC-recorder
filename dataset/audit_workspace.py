"""Audit local workspace and export validated rows only after successful checks."""
import argparse
import json
from collections import Counter
from pathlib import Path
from build_dataset import ROOT, read, require
from annotator_core import Workspace
from prepare_training import prepare

def audit(ws):
    games=ws.built_games()
    rows=prepare(ws.catalog,games,ws.team_sheets(),ws.decisions())
    by=Counter(r["tournament_id"] for r in rows)
    patch=Counter((r["regulation"],r["game_version"]) for r in rows)
    return {"games":len(games),"events":sum(len(g["events"]) for g in games),
            "reviewed_events":sum(e["reviewed"] for g in games for e in g["events"]),
            "decision_rows":len(rows),"rows_by_tournament":dict(by),
            "rows_by_patch":{"|".join(k):v for k,v in patch.items()},
            "split_possible":len(by)>=3,"note":"Three tournaments do not guarantee same-patch coverage."},rows
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--catalog",type=Path,required=True)
    p.add_argument("--workspace",type=Path,default=ROOT/"annotations/local")
    p.add_argument("--output",type=Path)
    a=p.parse_args()
    stats,rows=audit(Workspace(a.workspace,read(a.catalog)))
    print(json.dumps(stats,indent=2))
    if a.output:
        require(rows,"no eligible training rows")
        require(a.output.resolve().is_relative_to((ROOT/"processed").resolve()),"output must be dataset/processed")
        a.output.parent.mkdir(parents=True,exist_ok=True)
        with a.output.open("x",encoding="utf-8") as file:
            for row in rows:file.write(json.dumps(row,ensure_ascii=False)+"\n")
if __name__=="__main__":main()
