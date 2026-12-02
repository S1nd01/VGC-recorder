"""Validate explicitly annotated decisions and team sheets; export leakage-safe rows."""
import argparse
import json
import re
from pathlib import Path
from build_dataset import ROOT, require, integer, text_or_none, read
from validate_catalog import validate

TOKEN=re.compile(r"[a-z0-9][a-z0-9 .'-]{0,79}")
def token(x):
    require(isinstance(x,str),"missing token")
    x=x.strip().lower()
    require(TOKEN.fullmatch(x) is not None,"invalid English token")
    return x
def action(x):
    require(isinstance(x,str) and ":" in x,"action must be move:name or switch:species")
    k,v=x.split(":",1)
    require(k in ("move","switch"),"unsupported action")
    return k+":"+token(v)
def jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
def sheets(catalog, data):
    require(data.get("schema_version")==1,"sheet schema")
    sources={(t["id"],s["id"]):s for t in catalog["tournaments"] for s in t["sources"]}
    result={}
    for s in data["sheets"]:
        key=(s["tournament_id"],s["series_id"],s["player_id"])
        require(key not in result,"duplicate sheet")
        source=sources.get((key[0],s["source_id"]))
        require(source and source["training_permission"]=="authorized" and text_or_none(source.get("training_permission_evidence")),"sheet authorization missing")
        require(s.get("verified") is True and text_or_none(s.get("evidence")),"unverified sheet")
        roster={}
        require(len(s["pokemon"])==6,"six team members required")
        for p in s["pokemon"]:
            name=token(p["species"])
            moves=[token(m) for m in p["moves"]]
            require(name not in roster and len(moves)==4 and len(set(moves))==4,"duplicate species or invalid moves")
            require(text_or_none(p.get("ability")) and "item" in p and isinstance(p["item"],str),"ability and explicit item required")
            roster[name]=set(moves)
        result[key]=roster
    return result

def state_slots(raw):
    require(isinstance(raw,list) and len(raw)==2,"two active slots required")
    result={}
    for slot in raw:
        i=slot["slot"]; hp=slot.get("hp_percent")
        require(integer(i) and i in (1,2) and i not in result,"invalid slot")
        require(integer(hp) and 1<=hp<=100,"known living HP required for baseline")
        result[i]={"species":token(slot["species"]),"hp_percent":hp}
    require(len({x["species"] for x in result.values()})==2,"duplicate active species")
    return result

def prepare(catalog,games,sheet_data,annotation):
    require(not validate(catalog),"invalid catalog")
    require(annotation.get("schema_version")==1,"annotation schema")
    rosters=sheets(catalog,sheet_data)
    sources={(t["id"],s["id"]):(t,s) for t in catalog["tournaments"] for s in t["sources"]}
    index={}
    for g in games:
        gid=g["game_id"]
        require(gid not in index,"duplicate game")
        t,s=sources[(g["tournament_id"],g["source"]["id"])]
        require(s["kind"]=="vod" and s["training_permission"]=="authorized" and text_or_none(s.get("training_permission_evidence")),"game source authorization missing")
        require(g["regulation"]==t["regulation"] and g["division"]=="masters","wrong game scope")
        index[gid]=g
    rows=[]; seen=set(); used_events=set()
    for d in annotation["decisions"]:
        require(d.get("example_only") is not True and d.get("reviewed") is True and d.get("player_view_verified") is True,"review and player-view evidence required")
        require(text_or_none(d.get("state_evidence")) and text_or_none(d.get("selection_evidence")),"state/selection evidence required")
        g=index[d["game_id"]]; side=d["side"]; turn=d["turn"]
        require(side in ("A","B") and integer(turn) and turn>0,"invalid side/turn")
        key=(g["game_id"],side,turn)
        require(key not in seen,"duplicate turn decision")
        seen.add(key)
        st=d["state_timestamp_ms"]; dt=d["decision_timestamp_ms"]
        duration=g["source"]["end_ms"]-g["source"]["start_ms"]
        require(integer(st) and integer(dt) and 0<=st<=dt<duration,"invalid predecision timing")
        require(text_or_none(g.get("game_version")),"known game patch required")
        reg=token(g["regulation"]); patch=token(g["game_version"])
        state=d["pre_action_state"]
        own=state_slots(state["own_active"]); opp=state_slots(state["opponent_active"])
        roster=rosters[(g["tournament_id"],g["series_id"],g["players"][side])]
        other="B" if side=="A" else "A"
        opposing=rosters[(g["tournament_id"],g["series_id"],g["players"][other])]
        require(all(p["species"] in roster for p in own.values()) and all(p["species"] in opposing for p in opp.values()),"active species absent from sheet")
        events={e["event_id"]:e for e in g["events"]}
        require(len(events)==len(g["events"]),"duplicate event IDs")
        require(len(d["actions"])==2 and {a["slot"] for a in d["actions"]}=={1,2},"two slot selections required")
        for a in d["actions"]:
            i=a["slot"]; mon=own[i]["species"]
            require(a.get("selection_verified") is True and a.get("forced") is False,"explicit voluntary selection required")
            legal=[action(x) for x in a["legal_actions"]]
            chosen=action(a["chosen"])
            require(len(legal)>=2 and len(legal)==len(set(legal)) and chosen in legal,"invalid or forced action space")
            for x in legal:
                kind,name=x.split(":",1)
                require(name in roster[mon] if kind=="move" else name in roster and name not in {v["species"] for v in own.values()},"action outside sheet")
            e=events[a["evidence_event_id"]]
            require(e["reviewed"] is True and e["actor_side"]==side and e["turn"]==turn and dt<=e["timestamp_ms"]<duration,"invalid action event evidence")
            kind,name=chosen.split(":",1)
            require((kind=="move" and e["type"]=="MOVE" and token(e["move"])==name and token(e["species"])==mon) or
                    (kind=="switch" and e["type"]=="SWITCH_IN" and token(e["species"])==name),"event does not match chosen action")
            event_key=(g["game_id"],e["event_id"])
            require(event_key not in used_events,"event reused as selection")
            used_events.add(event_key)
            rows.append({"tournament_id":g["tournament_id"],"series_id":g["series_id"],"game_id":g["game_id"],
                "turn":turn,"side":side,"slot":i,"regulation":reg,"game_version":patch,"species":mon,
                "opponents":sorted(p["species"] for p in opp.values()),"hp_percent":own[i]["hp_percent"],
                "legal_actions":sorted(legal),"chosen":chosen})
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("catalog","games","sheets","decisions","output"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    require(a.output.resolve().is_relative_to((ROOT/"processed").resolve()),"output must be in dataset/processed")
    rows=prepare(read(a.catalog),jsonl(a.games),read(a.sheets),read(a.decisions))
    require(rows,"no eligible decisions")
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row,ensure_ascii=False)+"\n")
    print(f"Validated {len(rows)} slot decisions; no automatic legality or rights verification.")
if __name__=="__main__":
    main()
