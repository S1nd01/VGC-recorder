"""Versioned, evidence-bound structured match annotations for the JSON-only studio."""
from archive import require,integer,digest
from turn_review import read_report
from prepare_training import token

SIDES=("own","opponent")
STATS=("hp","atk","def","spa","spd","spe")
TARGETS=("own:1","own:2","opponent:1","opponent:2","self","all_opponents","all_adjacent","field","none")
def text(v,n=2000):
    return isinstance(v,str) and 0<len(v.strip())<=n
def nullable_text(v,n=100):
    return v is None or text(v,n)
def proof(row):
    require(isinstance(row,dict) and row.get("source")=="user_declared" and row.get("reviewed") is True and text(row.get("evidence")),"reviewed evidence required")
def template(raw):
    report,_=read_report(raw)
    return {"schema_version":1,"kind":"vgc_analyst_annotations","match_id":report["match_id"],
            "report_sha256":digest(raw),"teams":{"own":[],"opponent":[]},"states":[],"decisions":[],
            "training_authorized":False,"authorization_evidence":None,"session_id":None}
def validate(raw,doc):
    report,events=read_report(raw);expected=template(raw);duration=report["duration_ms"]
    uids=[e["event_uid"] for e in report["events"] if e.get("event_uid")]
    require(len(uids)==len(set(uids)),"duplicate event UID")
    require(isinstance(doc,dict) and set(doc)==set(expected) and all(doc[k]==expected[k] for k in ("schema_version","kind","match_id","report_sha256")),"annotation source mismatch")
    require(type(doc["training_authorized"]) is bool and nullable_text(doc["authorization_evidence"]) and nullable_text(doc["session_id"],80),"invalid authorization/session")
    if doc["training_authorized"]:require(text(doc["authorization_evidence"]) and text(doc["session_id"],80),"authorization evidence and session required")
    teams=doc["teams"];require(isinstance(teams,dict) and set(teams)==set(SIDES),"two team lists required")
    roster={}
    for side in SIDES:
        rows=teams[side];require(isinstance(rows,list) and len(rows)<=6,"at most six team members")
        roster[side]={}
        for p in rows:
            proof(p);species=token(p["species"])
            require(species not in roster[side],"duplicate species")
            moves=p.get("moves",[])
            require(isinstance(moves,list) and len(moves)<=4 and len({token(m) for m in moves})==len(moves),"invalid team moves")
            require(all(nullable_text(p.get(k)) for k in ("nickname","item","ability","nature","form")),"invalid team text")
            require(p.get("brought") is None or type(p["brought"]) is bool,"invalid brought flag")
            stats=p.get("stats")
            require(stats is None or isinstance(stats,dict) and set(stats)<=set(STATS) and all(x is None or integer(x) and x>0 for x in stats.values()),"invalid exact stats")
            roster[side][species]=p
        require(sum(p.get("brought") is True for p in rows)<=4,"at most four brought Pokémon")
    states=doc["states"];require(isinstance(states,list) and len(states)<=2000,"invalid states")
    by_id={}
    for s in states:
        proof(s);sid=s.get("state_id");ts=s.get("timestamp_ms");turn=s.get("turn")
        require(text(sid,80) and sid not in by_id and integer(ts) and 0<=ts<duration and (turn is None or integer(turn) and turn>0),"invalid state identity/time")
        require(s.get("phase") in ("predecision","execution","postturn","other"),"invalid phase")
        require(isinstance(s.get("sides"),dict) and set(s["sides"])==set(SIDES),"invalid state sides")
        for side in SIDES:
            data=s["sides"][side];require(isinstance(data,dict),"invalid side state");slots=data.get("active")
            require(isinstance(slots,list) and len(slots)==2 and all(isinstance(p,dict) for p in slots) and {p.get("slot") for p in slots}=={1,2},"two explicit slots required")
            seen=set()
            for p in slots:
                require(type(p["slot"]) is int and p.get("occupancy") in ("occupied","empty","unknown"),"invalid occupancy")
                species=p.get("species");hp=p.get("hp_percent");cur=p.get("hp_current");maximum=p.get("hp_max")
                require(hp is None or integer(hp) and 0<=hp<=100,"invalid HP")
                require((cur is None and maximum is None) or integer(cur) and integer(maximum) and 0<=cur<=maximum and maximum>0,"invalid HP ratio")
                if hp is not None and cur is not None:require(abs(hp-100*cur/maximum)<=1,"HP ratio inconsistent")
                if p["occupancy"]!="occupied":require(all(p.get(k) is None for k in ("species","hp_percent","hp_current","hp_max","status","boosts")),"unknown/empty slot must not assert attributes")
                if species is not None:
                    mon=token(species);require(mon not in seen and (not roster[side] or mon in roster[side] or len(roster[side])<6),"invalid active species");seen.add(mon)
                require(nullable_text(p.get("status")),"invalid status")
                boosts=p.get("boosts")
                require(boosts is None or isinstance(boosts,dict) and set(boosts)<=set(("atk","def","spa","spd","spe","accuracy","evasion")) and all(integer(v) and -6<=v<=6 for v in boosts.values()),"invalid boosts")
            conditions=data.get("conditions")
            require(conditions is None or isinstance(conditions,dict) and all(k in ("tailwind","reflect","light_screen","aurora_veil","safeguard","mist","sticky_web","stealth_rock","spikes","toxic_spikes") and (v is None or type(v) is bool) for k,v in conditions.items()),"invalid side conditions")
        field=s.get("field");require(isinstance(field,dict) and set(field)=={"weather","terrain","trick_room","gravity"} and all(nullable_text(field[k]) for k in ("weather","terrain")) and all(field[k] is None or type(field[k]) is bool for k in ("trick_room","gravity")),"invalid field state")
        by_id[sid]=s
    decisions=doc["decisions"];require(isinstance(decisions,list) and len(decisions)<=2000,"invalid decisions")
    # UID references are revision-bound and only active events can supply evidence.
    event_index={e.get("event_uid"):e for e in report["events"] if e.get("event_uid")}
    used=set();turns=set()
    def choice(c):
        require(isinstance(c,dict) and set(c)=={"kind","name","target"} and c["kind"] in ("move","switch","pass"),"invalid action")
        require(c["name"] is None if c["kind"]=="pass" else text(c["name"],80),"invalid action name")
        require(c["target"] is None or c["target"] in TARGETS,"invalid target")
        require(c["kind"]=="move" or c["target"] is None,"switch/pass cannot target")
        return (c["kind"],token(c["name"]) if c["name"] is not None else None,c["target"])
    for d in decisions:
        proof(d);state=by_id.get(d.get("state_id"));turn=d.get("turn");ts=d.get("timestamp_ms")
        require(state is not None and state["phase"]=="predecision" and integer(turn) and turn>0 and state["turn"]==turn and turn not in turns and integer(ts) and state["timestamp_ms"]<=ts<duration,"invalid decision/state binding")
        turns.add(turn);actions=d.get("actions")
        require(isinstance(actions,list) and len(actions)==2 and all(isinstance(a,dict) and integer(a.get("slot")) for a in actions) and {a["slot"] for a in actions}=={1,2},"two explicit decisions required")
        own={p["slot"]:p for p in state["sides"]["own"]["active"]}
        switches=set()
        for a in actions:
            require(type(a.get("forced")) is bool and type(a.get("legal_actions_complete")) is bool and text(a.get("evidence")),"decision evidence required")
            chosen=choice(a["chosen"]);legal=a.get("legal_actions")
            require(isinstance(legal,list) and 1<=len(legal)<=60,"explicit available choices required")
            keys=[choice(x) for x in legal]
            require(len(set(keys))==len(keys) and chosen in keys,"chosen action absent or duplicate")
            actor=own[a["slot"]];species=actor.get("species")
            if chosen[0]!="pass":require(actor["occupancy"]=="occupied" and species is not None,"known occupied actor required")
            if chosen[0]=="move":require(actor.get("hp_percent")!=0 and actor.get("hp_current")!=0,"fainted actor cannot choose a move")
            for kind,name,target in keys:
                if kind=="move" and species is not None and token(species) in roster["own"]:
                    known=roster["own"][token(species)].get("moves",[])
                    if len(known)==4:require(name in {token(m) for m in known},"move outside known team set")
                if kind=="switch":
                    require(name not in {token(p["species"]) for p in own.values() if p.get("species")} and (len(roster["own"])<6 or name in roster["own"]),"invalid switch candidate")
            if chosen[0]=="switch":
                require(chosen[1] not in switches,"same switch destination");switches.add(chosen[1])
            uid=a.get("evidence_event_uid")
            if uid is not None:
                e=event_index.get(uid)
                require(e is not None and uid not in used and e.get("review_required") is False and e.get("side")=="own" and e.get("turn")==turn and ts<=e["timestamp_ms"],"invalid execution evidence")
                require((chosen[0]=="move" and e["type"]=="MOVE" and token(e["species"])==token(species) and token(e["move"])==chosen[1]) or (chosen[0]=="switch" and e["type"]=="SWITCH_IN" and token(e["species"])==chosen[1]),"choice/execution mismatch")
                used.add(uid)
    return {"own_team_members":len(teams["own"]),"opponent_team_members":len(teams["opponent"]),"states":len(states),"decisions":len(decisions),
            "training_authorized":doc["training_authorized"],"training_eligible":False,
            "note":"Manually declared structured evidence. Legal actions/targets are not simulated; execution evidence does not establish target or predecision truth. No training promotion."}
