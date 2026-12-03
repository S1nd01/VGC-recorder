"""Generate review candidates and validate personal choices separately from tournament data."""
import argparse,json,sys
from pathlib import Path
from contextlib import closing
from archive import LOCAL,connect,decode,encode,require,integer,MAX_JSON
from build_dataset import convert_report,text_or_none,identifier
from prepare_training import token,action,state_slots

def load_match(db,bundle):
    row=db.execute("SELECT video_sha256,report_raw FROM matches WHERE bundle_id=?",(bundle,)).fetchone()
    require(row is not None,"unknown archive revision")
    report=decode(row[1]);return row[0],report,convert_report(report,report["duration_ms"])

def candidates(db,bundle):
    sha,report,events=load_match(db,bundle)
    known={};unknown=[]
    for e in events:
        if e["turn"] is None:unknown.append(e);continue
        known.setdefault(e["turn"],[]).append(e)
    return {"schema_version":1,"kind":"personal_review_candidates","bundle_id":bundle,"video_sha256":sha,
            "known_turns":[{"turn":t,"events":es,"own_move_candidates":[e["event_id"] for e in es if e["reviewed"] and e["report_side"]=="own" and e["type"]=="MOVE"]} for t,es in sorted(known.items())],
            "unknown_turn_events":unknown,"note":"Not a reconstructed predecision state; event order is observed execution, not exact speed. No guessed turns."}

def validate(db,docs):
    require(docs.get("schema_version")==1 and docs.get("example_only") is not True,"real annotation document required")
    result=[];seen_video=set()
    for doc in docs["matches"]:
        bundle=doc["bundle_id"];sha,report,events=load_match(db,bundle)
        require(sha not in seen_video,"duplicate video/revision in dataset");seen_video.add(sha)
        require(doc.get("training_authorized") is True and text_or_none(doc.get("authorization_evidence")),"explicit training authorization required")
        session=doc["session_id"];require(identifier(session),"stable session ID required")
        reg=token(doc["regulation"]);patch=token(doc["game_version"])
        roster={}
        require(doc.get("team_verified") is True and text_or_none(doc.get("team_evidence")) and len(doc["team"])==6,"verified own six-member team required")
        for p in doc["team"]:
            mon=token(p["species"]);moves=[token(m) for m in p["moves"]]
            require(mon not in roster and len(moves)==4 and len(set(moves))==4,"invalid roster")
            require(isinstance(p["item"],str) and text_or_none(p["ability"]),"explicit item and ability required")
            speed=p.get("speed")
            require(speed is None or integer(speed) and speed>0 and text_or_none(p.get("speed_evidence")),"invalid speed evidence")
            roster[mon]=dict(moves=moves,item=p["item"],ability=p["ability"],speed=speed)
        idx={e["event_id"]:e for e in events};used=set();turns=set()
        for d in doc["decisions"]:
            t=d["turn"];st=d["state_timestamp_ms"];dt=d["decision_timestamp_ms"]
            require(integer(t) and t>0 and t not in turns,"duplicate/invalid turn");turns.add(t)
            require(d.get("reviewed") is True and d.get("player_view_verified") is True and text_or_none(d.get("state_evidence")) and text_or_none(d.get("selection_evidence")),"reviewed predecision evidence required")
            require(integer(st) and integer(dt) and 0<=st<=dt<report["duration_ms"],"invalid predecision timing")
            own=state_slots(d["own_active"]);opp=state_slots(d["opponent_active"])
            require(all(x["species"] in roster for x in own.values()),"unknown own active")
            require(len(d["actions"])==2 and {a["slot"] for a in d["actions"]}=={1,2},"two voluntary slot choices required")
            for a in d["actions"]:
                slot=a["slot"];mon=own[slot]["species"]
                require(a.get("selection_verified") is True and a.get("forced") is False,"voluntary verified choice required")
                legal=[action(x) for x in a["legal_actions"]];chosen=action(a["chosen"])
                require(2<=len(legal)<=10 and len(set(legal))==len(legal) and chosen in legal,"invalid legal actions")
                for x in legal:
                    k,n=x.split(":",1)
                    require(n in roster[mon]["moves"] if k=="move" else n in roster and n not in {v["species"] for v in own.values()},"action outside team")
                event=a["evidence_event_id"];e=idx[event]
                require(event not in used and e["reviewed"] and e["report_side"]=="own" and e["turn"]==t and dt<=e["timestamp_ms"],"invalid event evidence")
                k,n=chosen.split(":",1)
                require((k=="move" and e["type"]=="MOVE" and token(e["species"])==mon and token(e["move"])==n) or (k=="switch" and e["type"]=="SWITCH_IN" and token(e["species"])==n),"event/action mismatch")
                used.add(event)
                # Additional team attributes are archived, not yet features of the baseline.
                result.append({"source_kind":"personal","session_id":session,"tournament_id":"personal-"+session,
                    "game_id":"personal:"+sha,"bundle_id":bundle,"turn":t,"side":"A","slot":slot,
                    "regulation":reg,"game_version":patch,"species":mon,"opponents":sorted(v["species"] for v in opp.values()),
                    "hp_percent":own[slot]["hp_percent"],"legal_actions":sorted(legal),"chosen":chosen,
                    "team_attributes":{k:roster[mon][k] for k in ("item","ability","speed")}})
    require(result,"no validated personal decisions");return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--db",type=Path,default=LOCAL/"vgc.sqlite3")
    sub=p.add_subparsers(dest="command",required=True)
    c=sub.add_parser("candidates");c.add_argument("bundle_id");c.add_argument("output",type=Path)
    v=sub.add_parser("validate");v.add_argument("annotations",type=Path);v.add_argument("output",type=Path)
    a=p.parse_args()
    require(a.db.is_file() and a.output.resolve().is_relative_to(LOCAL.resolve()),"existing database and local output required")
    with closing(connect(a.db)) as db:
        if a.command=="candidates":content=encode(candidates(db,a.bundle_id))
        else:
            require(a.annotations.stat().st_size<=MAX_JSON,"annotation too large")
            content="".join(encode(r)+"\n" for r in validate(db,decode(a.annotations.read_bytes())))
    with a.output.open("x",encoding="utf-8") as file:file.write(content)
    print("Saved",a.output)
if __name__=="__main__":main()
