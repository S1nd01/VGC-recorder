"""Explicitly selected, evidence-bound JSON-only imitation dataset. No video identity assumed."""
import argparse
from collections import Counter
from pathlib import Path
from contextlib import closing
from archive import LOCAL,MAX_JSON,decode,encode,digest,require,integer
from archive_integrity import open_readonly
from analyst_archive import DEFAULT,source
from analyst_export import validate as validate_export
from analyst_annotations import validate as validate_annotations,text
from prepare_training import token
from build_dataset import identifier
from train_personal import train as train_models
from neural_package import package as neural_package
from model_package import package as empirical_package

def template():
    return {"schema_version":1,"kind":"vgc_analyst_training_selection",
            "regulation":None,"game_version":None,"matches":[],
            "validation_sessions":[],"test_sessions":[],
            "note":"Select exact export and annotation hashes, verified turns, and actual independent session groups. No implicit training."}

def rows_for(db,selection):
    require(selection.get("schema_version")==1 and selection.get("kind")=="vgc_analyst_training_selection","invalid selection")
    reg=token(selection.get("regulation"));patch=token(selection.get("game_version"))
    entries=selection.get("matches")
    require(isinstance(entries,list) and 0<len(entries)<=10000,"explicit match selection required")
    rows=[];seen_match=set();seen_report=set();seen_analysis=set();seen_game=set()
    for entry in entries:
        sha=entry["export_sha256"];aid=entry["annotation_sha256"]
        require(text(entry.get("identity_evidence")) and identifier(entry.get("game_key")),"verified distinct game key/evidence required")
        require(entry["game_key"] not in seen_game,"duplicate declared game key")
        seen_game.add(entry["game_key"])
        raw=source(db,sha)
        stored=db.execute("SELECT export_raw FROM analyst_imports WHERE export_sha256=?",(sha,)).fetchone()
        parts,info=validate_export(stored[0])
        require(parts["report"]==raw and info["export_sha256"]==sha,"export mismatch")
        match=info["match_id"];rsha=info["report_sha256"];analysis=info["analysis_id"]
        require(match not in seen_match and rsha not in seen_report and (analysis is None or analysis not in seen_analysis),"duplicate match/report/analysis revision")
        seen_match.add(match);seen_report.add(rsha)
        if analysis is not None:seen_analysis.add(analysis)
        # Legacy metadata can be used only after explicit scope review of this exact match.
        require(entry.get("scope_verified") is True and text(entry.get("scope_evidence")),"verified match scope required")
        meta=info["metadata"]
        if meta is not None:
            for k,v in (("regulation",reg),("game_version",patch)):
                require(meta[k] is None or token(meta[k])==v,"export metadata conflicts with training scope")
        row=db.execute("SELECT annotation_raw FROM analyst_annotations WHERE export_sha256=? AND annotation_sha256=?",(sha,aid)).fetchone()
        require(row is not None and digest(sha.encode()+b"\n"+row[0])==aid,"annotation revision mismatch")
        doc=decode(row[0]);validate_annotations(raw,doc)
        require(doc["training_authorized"] is True and text(doc["authorization_evidence"]) and identifier(doc["session_id"]),"authorized independent session required")
        session=doc["session_id"]
        team=doc["teams"]["own"];roster={token(p["species"]):p for p in team}
        require(len(roster)==6 and all(len(p.get("moves",[]))==4 and text(p.get("item")) and text(p.get("ability")) and type(p.get("brought")) is bool for p in team),"complete own team, item, ability and brought flags required")
        require(sum(p["brought"] for p in team)==4,"four verified brought Pokemon required")
        turns=entry.get("turns")
        require(isinstance(turns,list) and 0<len(turns)<=2000 and all(integer(t) and t>0 for t in turns) and len(set(turns))==len(turns),"explicit distinct turns required")
        decisions={d["turn"]:d for d in doc["decisions"]};states={s["state_id"]:s for s in doc["states"]}
        require(set(turns)<=set(decisions),"selected turn is not annotated")
        for t in sorted(turns):
            d=decisions[t];s=states[d["state_id"]]
            own={p["slot"]:p for p in s["sides"]["own"]["active"]}
            opp=s["sides"]["opponent"]["active"]
            require(all(p["occupancy"]=="occupied" and p.get("species") and integer(p.get("hp_percent")) and 0<p["hp_percent"]<=100 for p in list(own.values())+opp),"four known living predecision slots required")
            own_names={token(p["species"]) for p in own.values()};opp_names=sorted(token(p["species"]) for p in opp)
            require(len(own_names)==2 and len(set(opp_names))==2 and all(m in roster and roster[m]["brought"] for m in own_names),"invalid active roster")
            for a in sorted(d["actions"],key=lambda x:x["slot"]):
                require(a["forced"] is False and a["legal_actions_complete"] is True and a.get("evidence_event_uid"),"voluntary complete choice and reviewed execution evidence required")
                # Current model ignores targets. Preserve exact structured choices in row;
                # refuse unknown targets, passes and unsupported projections.
                def project(c):
                    kind=c["kind"];name=token(c["name"]) if c["name"] is not None else None
                    require(kind in ("move","switch"),"unsupported action for single-slot model")
                    if kind=="move":require(c["target"] is not None,"known move target required")
                    else:require(name in roster and roster[name]["brought"] and name not in own_names,"switch outside brought team")
                    return kind+":"+name
                legal=sorted({project(c) for c in a["legal_actions"]})
                chosen=project(a["chosen"])
                require(2<=len(legal)<=10 and chosen in legal,"at least two distinct projected choices required")
                actor=own[a["slot"]];mon=token(actor["species"])
                rows.append({"source_kind":"analyst_json","game_id":"analyst-json:"+entry["game_key"],"session_id":session,
                    "tournament_id":"analyst-json-"+session,"match_id":match,"export_sha256":sha,"annotation_sha256":aid,"report_sha256":rsha,
                    "turn":t,"side":"A","slot":a["slot"],"regulation":reg,"game_version":patch,"species":mon,
                    "opponents":opp_names,"hp_percent":actor["hp_percent"],"legal_actions":legal,"chosen":chosen,
                    "structured_chosen":a["chosen"],"structured_legal_actions":a["legal_actions"],"evidence_event_uid":a["evidence_event_uid"],
                    "state_id":s["state_id"],"state_timestamp_ms":s["timestamp_ms"],"decision_timestamp_ms":d["timestamp_ms"]})
    require(0<len(rows)<=50000,"bounded nonempty training rows required")
    return rows

def split_ids(selection,rows):
    val=selection.get("validation_sessions");test=selection.get("test_sessions")
    require(isinstance(val,list) and isinstance(test,list) and all(identifier(s) for s in val+test) and len(set(val+test))==len(val+test),"distinct holdout session IDs required")
    sessions={r["session_id"] for r in rows}
    require(val and test and set(val+test)<=sessions and sessions-set(val+test),"three nonempty independent session groups required")
    return ["analyst-json-"+s for s in val],["analyst-json-"+s for s in test]

def prepare(db,selection):
    rows=rows_for(db,selection)
    val,test=split_ids(selection,rows)
    summary={"kind":"vgc_analyst_training_readiness","validated_rows":len(rows),"declared_games":len({r["game_id"] for r in rows}),
             "sessions":dict(sorted(Counter(r["session_id"] for r in rows).items())),
             "validation_sessions":selection["validation_sessions"],"test_sessions":selection["test_sessions"],
             "note":"Declared identity/evidence; no video hash or independent proof of game uniqueness. Single-slot imitation projection, not joint targets, value or decision quality."}
    return rows,val,test,summary

def train(db,selection,epochs=15):
    rows,val,test,summary=prepare(db,selection)
    raw,emp,net=train_models(rows,token(selection["regulation"]),token(selection["game_version"]),val,test,epochs,source_kind="analyst_json")
    require(len(raw)<=MAX_JSON,"dataset exceeds current package limit")
    emp["source_kind"]="analyst_json";net["source_kind"]="analyst_json"
    ep=empirical_package(encode(emp).encode(),raw);np=neural_package(encode(net).encode(),raw)
    return raw,emp,net,ep,np,summary

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--db",type=Path,default=DEFAULT)
    sub=p.add_subparsers(dest="command",required=True)
    for name in ("template","prepare","train"):
        q=sub.add_parser(name);q.add_argument("--output",type=Path,required=True)
        if name!="template":q.add_argument("--selection",type=Path,required=True)
        if name=="train":q.add_argument("--epochs",type=int,default=15)
    a=p.parse_args()
    require(a.output.resolve().is_relative_to(LOCAL.resolve()) and not a.output.exists(),"new local output required")
    if a.command=="template":
        a.output.parent.mkdir(parents=True,exist_ok=True)
        with a.output.open("x",encoding="utf-8") as file:file.write(encode(template())+"\n")
        return
    require(a.selection.is_file() and a.selection.stat().st_size<=MAX_JSON,"bounded selection required")
    selection_raw=a.selection.read_bytes();require(len(selection_raw)<=MAX_JSON,"selection too large")
    selection=decode(selection_raw)
    with closing(open_readonly(a.db)) as db:
        if a.command=="prepare":
            rows,_,_,summary=prepare(db,selection)
            data={"rows.jsonl":"".join(encode(r)+"\n" for r in rows).encode()}
        else:
            raw,emp,net,ep,np,summary=train(db,selection,a.epochs)
            data={"rows.jsonl":raw,**{name:encode(value).encode() for name,value in (("policy.json",emp),("neural.json",net),("model-package.json",ep),("neural-package.json",np))}}
    summary["selection_sha256"]=digest(selection_raw)
    data["selection.json"]=selection_raw;data["readiness.json"]=encode(summary).encode()
    a.output.mkdir(parents=True,exist_ok=False)
    for name,raw in data.items():
        with (a.output/name).open("xb") as file:file.write(raw)
    print(encode(summary))
if __name__=="__main__":main()
