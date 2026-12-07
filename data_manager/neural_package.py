"""Reproduce an experimental personal MLP and package it for offline use."""
import argparse,base64,math,sys,re
from pathlib import Path
from archive import LOCAL,MAX_JSON,decode,encode,digest,require,integer
from prepare_training import token,action
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"ml"))
import neural_policy as neural
from policy import split

def validate_model(model):
    require(model.get("schema_version")==1 and model.get("kind")=="champions_personal_mlp","unsupported neural model")
    require(model.get("architecture")=={"hashed_features":64,"hidden":16,"activation":"tanh"},"wrong architecture")
    scope=model["scope"]
    require(all(token(scope[k])==scope[k] for k in ("regulation","game_version")),"invalid scope")
    require(integer(model.get("training_rows")) and model["training_rows"]>0,"invalid training rows")
    require(isinstance(model.get("dataset_sha256"),str) and re.fullmatch(r"[a-f0-9]{64}",model["dataset_sha256"]),"invalid dataset digest")
    net=model["parameters"]
    def vector(v,n):
        return isinstance(v,list) and len(v)==n and all(type(x) in (float,int) and math.isfinite(x) and abs(x)<=10000 for x in v)
    require(isinstance(net["w"],list) and len(net["w"])==16 and all(vector(v,64) for v in net["w"]) and vector(net["b"],16) and vector(net["v"],16),"invalid parameters")
    return net

def normalize_context(row,scope):
    require(all(token(row[k])==scope[k] for k in ("regulation","game_version")),"model scope mismatch")
    species=token(row["species"]);opp=row["opponents"]
    require(isinstance(opp,list) and len(opp)==2,"two opponent slots required")
    opp=sorted(token(x) for x in opp);require(len(set(opp))==2,"ambiguous opponent slots")
    hp=row["hp_percent"];require(integer(hp) and 1<=hp<=100,"invalid HP")
    choices=row["legal_actions"];require(isinstance(choices,list) and 2<=len(choices)<=10,"invalid legal actions")
    legal=sorted(action(x) for x in choices);require(len(set(legal))==len(legal),"duplicate actions")
    return dict(scope,species=species,opponents=opp,hp_percent=hp,legal_actions=legal)

def verify(model,raw):
    net=validate_model(model)
    require(digest(raw)==model["dataset_sha256"],"dataset hash mismatch")
    rows=[decode(line) for line in raw.splitlines() if line.strip()]
    require(rows and len(rows)<=50000,"bounded nonempty dataset required")
    source=model.get("source_kind","personal")
    require(source in ("personal","analyst_json"),"unsupported training source")
    prefix="personal-" if source=="personal" else "analyst-json-"
    game_prefix="personal:" if source=="personal" else "analyst-json:"
    seen=set();games={};game_meta={};match_games={};report_games={}
    for row in rows:
        ctx=normalize_context(row,model["scope"])
        require(all(row[k]==ctx[k] for k in ctx if k not in ("opponents","legal_actions")) and
                sorted(row["opponents"])==ctx["opponents"] and sorted(row["legal_actions"])==ctx["legal_actions"] and row["chosen"] in ctx["legal_actions"],"noncanonical row")
        session=token(row["session_id"]);game=row["game_id"]
        require(row.get("source_kind")==source and row["tournament_id"]==prefix+session and isinstance(game,str) and game.startswith(game_prefix),"session identity required")
        if source=="analyst_json":
            for k in ("export_sha256","annotation_sha256","report_sha256"):
                require(isinstance(row.get(k),str) and re.fullmatch(r"[a-f0-9]{64}",row[k]),"missing Analyst source digest")
            match=row.get("match_id");require(isinstance(match,str) and match.startswith("match-"),"missing match ID")
            meta=tuple(row[k] for k in ("match_id","export_sha256","annotation_sha256","report_sha256"))
            require(game_meta.setdefault(game,meta)==meta and match_games.setdefault(match,game)==game and report_games.setdefault(row["report_sha256"],game)==game,"duplicate/mixed Analyst revisions")
        require(games.setdefault(game,session)==session,"game crosses sessions")
        key=(game,row["turn"],row["slot"])
        require(integer(row["turn"]) and row["turn"]>0 and integer(row["slot"]) and row["slot"] in (1,2) and key not in seen,"duplicate or invalid decision")
        seen.add(key)
    val=model["validation_sessions"];test=model["test_sessions"]
    require(isinstance(val,list) and isinstance(test,list) and all(isinstance(s,str) for s in val+test),"invalid holdout")
    tr,va,te=split(rows,[prefix+v for v in val],[prefix+v for v in test])
    require(len(tr)==model["training_rows"] and sorted({r["session_id"] for r in tr})==model["train_sessions"],"training partition mismatch")
    settings=model.get("training_settings")
    require(isinstance(settings,dict) and set(settings)=={"epochs","lr","seed"} and integer(settings["epochs"]) and 1<=settings["epochs"]<=100 and settings["lr"]==.03 and settings["seed"]==42,"retrain with current deterministic trainer")
    # Replay the deterministic optimizer. Floating point library differences can cause tiny errors.
    reproduced,loss=neural.fit(tr,**settings)
    def close(a,b):
        if isinstance(a,list):return isinstance(b,list) and len(a)==len(b) and all(close(x,y) for x,y in zip(a,b))
        return isinstance(b,(float,int)) and math.isclose(a,b,rel_tol=1e-8,abs_tol=1e-10)
    require(all(close(reproduced[k],net[k]) for k in ("w","b","v")) and close(loss,model.get("training_loss")),"training reproduction mismatch")
    return {"validation":neural.evaluate(net,va),"test":neural.evaluate(net,te)}

def package(model_raw,rows_raw):
    model=decode(model_raw);metrics=verify(model,rows_raw)
    return {"schema_version":1,"kind":"vgc_neural_package","sha256":digest(model_raw),
            "model_base64":base64.b64encode(model_raw).decode("ascii"),"verified_metrics":metrics,
            "note":"Checksum and deterministic training reproduction; no signature, truth/permission verification or win probability."}

def unpack(raw):
    obj=decode(raw)
    require(obj.get("schema_version")==1 and obj.get("kind")=="vgc_neural_package","neural package required")
    data=base64.b64decode(obj["model_base64"],validate=True)
    require(0<len(data)<=MAX_JSON and digest(data)==obj.get("sha256"),"model checksum mismatch")
    model=decode(data);validate_model(model);return model

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--model",type=Path,required=True);p.add_argument("--rows",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    require(a.output.resolve().is_relative_to(LOCAL.resolve()) and not a.output.exists(),"new local output required")
    for path in (a.model,a.rows):require(path.stat().st_size<=MAX_JSON,"input too large")
    result=package(a.model.read_bytes(),a.rows.read_bytes())
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf-8") as file:file.write(encode(result)+"\n")
    print("Neural package verified and saved. No production certification.")
if __name__=="__main__":main()
