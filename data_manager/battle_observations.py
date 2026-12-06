"""HP observations and opt-in exact activation text, separate from training."""
import re
from collections import Counter
from archive import require
from battle_identity import norm
from video_ocr import selection_counter

def hp_analysis(events,state):
    membership=state["event_membership"];last={};changes=[];observations=[];repeated=0;excluded=[]
    frame_counts=Counter((membership.get(e["event_id"]),e["timestamp_ms"]) for e in events if e["type"]=="HP_OBSERVATION" and membership.get(e["event_id"]))
    for e in events:
        if e["type"]!="HP_OBSERVATION":continue
        if selection_counter(e["pokemon"] or "",(e["hp_percent"],e["hp_current"],e["hp_max"])):
            excluded.append(e["event_id"]);continue
        # Only pair reviewed readings of a known combatant during a known active stint.
        key=membership.get(e["event_id"])
        row={k:e[k] for k in ("event_id","timestamp_ms","report_side","species","pokemon","reviewed","hp_percent","hp_current","hp_max")}
        row["entry_event_id"]=key
        observations.append(row)
        if not key or not e["reviewed"] or e["hp_percent"] is None:continue
        if frame_counts[(key,e["timestamp_ms"])]>1:
            last.pop(key,None);continue
        old=last.get(key);last[key]=e
        if old is None:continue
        if old["hp_max"]!=e["hp_max"]:continue
        if old["hp_current"] is not None and e["hp_current"] is not None:
            delta=e["hp_current"]-old["hp_current"];unit="hp"
        else:
            delta=e["hp_percent"]-old["hp_percent"];unit="percentage_points"
        if delta==0:repeated+=1;continue
        changes.append({"from_event_id":old["event_id"],"to_event_id":e["event_id"],"entry_event_id":key,
                        "species":e["species"],"side":e["report_side"],"delta":delta,"unit":unit,
                        "elapsed_ms":e["timestamp_ms"]-old["timestamp_ms"],"cause":None,
                        "classification":"net_decrease" if delta<0 else "net_increase"})
    return {"observations":observations,"excluded_selection_counters":excluded,"unchanged_pairs":repeated,"changes":changes,
            "note":"Net observed changes, not damage per move. Intermediate damage/healing, animation and unobserved transitions may be missing."}

def activation_candidates(trace,lexicon):
    # A user-calibrated vocabulary, not a legality list. No inference of hidden sets.
    require(lexicon.get("schema_version")==1 and lexicon.get("example_only") is not True,"calibrated activation vocabulary required")
    lookup={}
    for category in ("item","ability"):
        values=lexicon.get(category,[])
        require(isinstance(values,list) and len(values)<=300 and all(isinstance(s,str) and 1<=len(s.strip())<=100 for s in values),"invalid vocabulary")
        for value in values:
            key=norm(value)
            require(key not in lookup,"duplicate/ambiguous activation vocabulary")
            lookup[key]=(category,value.strip())
    require(lookup,"empty vocabulary")
    results=[];last={}
    # Possessive banner, or explicit English item-use phrase. Text only; candidate.
    possessive=re.compile(r"^(.{1,80}?)[’']s\s+(.{1,100}?)[!.]?$",re.I)
    item_use=re.compile(r"^(.{1,80}?)\s+(?:used|restored (?:its )?HP using)\s+its\s+(.{1,100}?)[!.]?$",re.I)
    for frame in trace["frames"]:
        if not frame["decoded"] or frame["clipped"]:continue
        ts=frame["timestamp_ms"]
        for line in frame["lines"]:
            text=" ".join(line.split())
            match=item_use.fullmatch(text);explicit=match is not None
            if not match:match=possessive.fullmatch(text)
            if not match:continue
            actor,value=match.groups();entry=lookup.get(norm(value))
            if not entry or (explicit and entry[0]!="item"):continue
            category,name=entry;key=(norm(actor),category,norm(name))
            old=last.get(key);last[key]=ts
            if old is not None and ts-old<=2500:continue
            results.append({"timestamp_ms":ts,"display_label":actor,"attribute":category,"value":name,
                            "evidence":line,"review_required":True,"species":None,"side":None})
    return {"candidates":results,"by_attribute":dict(Counter(x["attribute"] for x in results)),
            "note":"Exact text candidates only. A banner does not prove a held item or current ability; review video, including copied abilities and item changes."}
