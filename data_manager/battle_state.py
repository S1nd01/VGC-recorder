"""Conservative partial field reconstruction from already reviewed events."""
from itertools import groupby
from battle_identity import norm

SIDES=("own","opponent")
TRANSITIONS={"SWITCH_IN","SWITCH_OUT","FAINT"}
def reconstruct(events):
    active={s:{} for s in SIDES}
    issues=[];snapshots=[];epochs={s:0 for s in SIDES};memberships={}
    def invalidate(s,e,reason):
        active[s].clear();epochs[s]+=1
        issues.append({"event_id":e["event_id"],"side":s,"reason":reason})
    for ts,group in groupby(events,key=lambda e:e["timestamp_ms"]):
        batch=list(group)
        # Multiple same-timestamp transitions involving the same side/species
        # can be ambiguous. Do not invent order between different event types.
        conflicts=set()
        seen={}
        for e in batch:
            s=e["report_side"];m=norm(e["species"])
            if e["type"] in TRANSITIONS and s in SIDES and m:
                key=(s,m);old=seen.setdefault(key,e["type"])
                if old!=e["type"]:conflicts.add(s)
        changed=False
        for e in batch:
            s=e["report_side"];m=norm(e["species"]);k=e["type"]
            if k not in TRANSITIONS:continue
            changed=True
            if s not in SIDES:
                for side in SIDES:invalidate(side,e,"transition_side_unknown")
                continue
            if not e["reviewed"] or not m or s in conflicts:
                invalidate(s,e,"unverified_or_ambiguous_transition");continue
            if k=="SWITCH_IN":
                if m in active[s]:
                    invalidate(s,e,"repeated_entry_without_exit")
                if len(active[s])>=2:
                    invalidate(s,e,"capacity_conflict")
                active[s][m]={"species":e["species"],"entry_event_id":e["event_id"],"entry_ms":ts}
            else:
                if m not in active[s]:
                    invalidate(s,e,"exit_without_known_entry")
                else:del active[s][m]
        # Never use same-timestamp entry/exit to assert the pre-action state.
        for e in batch:
            s=e["report_side"];m=norm(e["species"])
            if e["type"] in ("MOVE","HP_OBSERVATION"):
                member=active.get(s,{}).get(m)
                if e["reviewed"] and member and not changed:
                    memberships[e["event_id"]]=member["entry_event_id"]
                if e["type"]=="MOVE" and e["reviewed"] and s in SIDES and m and not member:
                    invalidate(s,e,"reviewed_actor_not_in_known_active");changed=True
        if changed:
            snapshots.append({"timestamp_ms":ts,"known_active":{s:[dict(x) for x in active[s].values()] for s in SIDES},
                              "complete_state":False,"epochs":dict(epochs)})
    return {"snapshots":snapshots,"issues":issues,"event_membership":memberships,
            "note":"Partial post-event snapshots only. Missing OCR transitions can invalidate them; not predecision states, exact slots, or training labels."}
