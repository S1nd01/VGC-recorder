"""Import authorized, locally annotated Champions games. No media download."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from validate_catalog import validate

ROOT = Path(__file__).resolve().parent
TYPES = {"TURN","SWITCH_IN","SWITCH_OUT","FAINT","MOVE","DAMAGE","HEAL","HP_OBSERVATION"}
ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,79}")
def require(ok, message):
    if not ok:
        raise ValueError(message)
def integer(x):
    return type(x) is int
def identifier(x):
    return isinstance(x,str) and ID.fullmatch(x) is not None
def read(path):
    return json.loads(path.read_text(encoding="utf-8"))
def text_or_none(x):
    return x.strip() if isinstance(x,str) and x.strip() and x.strip().lower()!="null" else None
def lookup(catalog, tournament, source):
    matches=[(t,s) for t in catalog["tournaments"] if t["id"]==tournament
             for s in t["sources"] if s["id"]==source]
    require(len(matches)==1,"unknown tournament/source pair")
    t,s=matches[0]
    require(s["kind"]=="vod","game source must be a VOD")
    require(s["training_permission"]=="authorized" and text_or_none(s.get("training_permission_evidence")),
            "training authorization and evidence required")
    return t,s

def convert_report(report, duration):
    require(report.get("platform")=="Pokemon Champions","wrong platform")
    require(report.get("schema_version") in (1,2),"unsupported report schema")
    require(report.get("duration_ms")==duration,"report duration must equal annotated segment duration")
    require(isinstance(report.get("events"),list),"events required")
    events=[]
    for i,raw in enumerate(report["events"]):
        require(isinstance(raw,dict),"invalid event")
        ts=raw.get("timestamp_ms"); turn=raw.get("turn"); kind=raw.get("type")
        require(integer(ts) and 0<=ts<duration,"event outside game")
        require(turn is None or integer(turn) and turn>0,"invalid turn")
        require(isinstance(kind,str) and kind in TYPES,"unknown event type")
        require(type(raw.get("review_required")) is bool,"explicit review status required")
        hp=raw.get("hp_percent"); current=raw.get("hp_current"); maximum=raw.get("hp_max")
        require(hp is None or integer(hp) and 0<=hp<=100,"invalid HP percent")
        require((current is None and maximum is None) or
                (integer(current) and integer(maximum) and 0<=current<=maximum and maximum>0),
                "invalid HP ratio")
        side=raw.get("side")
        require(side in (None,"","unknown","own","opponent"),"invalid report side")
        # Broadcast players are not automatically identical to own/opponent.
        events.append({"event_id":f"e{i:06d}","timestamp_ms":ts,"turn":turn,"type":kind,
            "reviewed":not raw["review_required"],"report_side":side if side in ("own","opponent") else None,
            "actor_side":None,"pokemon":text_or_none(raw.get("pokemon")),
            "species":text_or_none(raw.get("species")),"move":text_or_none(raw.get("move")),
            "target":text_or_none(raw.get("target")),"target_species":text_or_none(raw.get("target_species")),
            "hp_percent":hp,"hp_current":current,"hp_max":maximum,
            "evidence":text_or_none(raw.get("evidence")),"turn_source":text_or_none(raw.get("turn_source"))})
    return sorted(events,key=lambda e:e["timestamp_ms"])

def build(catalog, manifest, directory):
    errors=validate(catalog)
    require(not errors,"invalid catalog: "+"; ".join(errors))
    require(manifest.get("schema_version")==1,"unsupported manifest schema")
    require(isinstance(manifest.get("games"),list),"games array required")
    output=[]; ids=set(); spans={}; series={}
    for entry in manifest["games"]:
        t,s=lookup(catalog,entry["tournament_id"],entry["source_id"])
        require(entry.get("division")=="masters","only Masters supported")
        sid=entry.get("series_id"); number=entry.get("game_number")
        require(identifier(sid) and integer(number) and number>0,"invalid series/game")
        game_id=f"{t['id']}:{sid}:{number}"
        require(game_id not in ids,"duplicate canonical game ID")
        ids.add(game_id)
        players=entry.get("players")
        require(isinstance(players,dict) and set(players)=={"A","B"} and
                all(identifier(x) for x in players.values()) and players["A"]!=players["B"],"two stable player IDs required")
        pair=tuple(sorted(players.values()))
        key=(t["id"],sid)
        require(key not in series or series[key]==pair,"inconsistent players in series")
        series[key]=pair
        start=entry.get("start_ms");end=entry.get("end_ms")
        require(integer(start) and integer(end) and 0<=start<end,"invalid VOD interval")
        require(all(end<=a or start>=b for a,b in spans.get(s["id"],[])),"overlapping VOD segments")
        spans.setdefault(s["id"],[]).append((start,end))
        patch=text_or_none(entry.get("game_version"))
        relative=Path(entry["report"])
        path=(directory/relative).resolve()
        require(not relative.is_absolute() and path.is_relative_to(directory.resolve()),"report path outside manifest directory")
        raw=path.read_bytes()
        events=convert_report(json.loads(raw),end-start)
        mapping=entry.get("report_side_mapping")
        if mapping is not None:
            require(isinstance(mapping,dict) and set(mapping)=={"own","opponent"} and
                    set(mapping.values())=={"A","B"} and text_or_none(entry.get("side_mapping_evidence")),
                    "explicit bijective side mapping and evidence required")
            for event in events:
                if event["reviewed"]:
                    event["actor_side"]=mapping.get(event["report_side"])
        output.append({"schema_version":1,"game_id":game_id,"tournament_id":t["id"],"series_id":sid,
            "game_number":number,"regulation":t["regulation"],"game_version":patch,"division":"masters",
            "players":players,"source":{"id":s["id"],"url":s["url"],"start_ms":start,"end_ms":end,
            "training_permission_evidence":s["training_permission_evidence"]},
            "report_sha256":hashlib.sha256(raw).hexdigest(),"side_mapping_evidence":entry.get("side_mapping_evidence"),
            "events":events,"decisions":[],"status":"needs_decision_annotation"})
    return output

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog",type=Path,default=ROOT/"sources/tournaments.json")
    parser.add_argument("--manifest",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    try:
        games=build(read(args.catalog),read(args.manifest),args.manifest.resolve().parent)
        require(args.output.resolve().is_relative_to((ROOT/"processed").resolve()),"output must be inside dataset/processed")
        args.output.parent.mkdir(parents=True,exist_ok=True)
        with args.output.open("x",encoding="utf-8") as file:
            for game in games:
                file.write(json.dumps(game,ensure_ascii=False,allow_nan=False)+"\n")
    except (ValueError,TypeError,KeyError,OSError) as exc:
        parser.exit(1,f"Dataset rejected: {exc}\n")
    print(f"Imported {len(games)} games; {sum(len(g['events']) for g in games)} candidate events; 0 training decisions.")
if __name__=="__main__":
    main()
