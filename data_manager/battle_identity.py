"""Exact, evidence-bound identity suggestions; no fuzzy name or side assignment."""
from collections import defaultdict
from archive import require
from build_dataset import text_or_none

def norm(value):
    return " ".join((value or "").casefold().split())

def suggest(events,aliases=()):
    # Explicit human-verified aliases are match-wide roster information, not event labels.
    known=defaultdict(set)
    for row in aliases:
        require(isinstance(row,dict) and row.get("reviewed") is True and text_or_none(row.get("evidence")),"verified alias evidence required")
        label=norm(text_or_none(row.get("label")));species=text_or_none(row.get("species"));side=row.get("side")
        require(label and species and side in ("own","opponent"),"invalid alias")
        known[label].add((side,species))
    output=[]
    # Only use reviewed identities from preceding timestamps (never later events).
    # Contradictory aliases remain ambiguous, rather than silently choosing one.
    from itertools import groupby
    for _,group in groupby(events,key=lambda e:e["timestamp_ms"]):
        batch=list(group)
        for e in batch:
            label=norm(e["pokemon"])
            if not label or e["type"]=="TURN":continue
            side=e["report_side"];species=e["species"]
            choices=sorted((s,m) for s,m in known[label] if (side is None or s==side) and (species is None or norm(species)==norm(m)))
            out={"event_id":e["event_id"],"label":e["pokemon"],"reported_side":side,"reported_species":species,
                 "reviewed":e["reviewed"],"candidate_side":None,"candidate_species":None,"source":None}
            if not e["reviewed"] and len(choices)==1:
                out.update(candidate_side=choices[0][0],candidate_species=choices[0][1],source="exact_verified_alias_or_prior_event")
            elif len(choices)>1:out["source"]="ambiguous"
            elif known[label] and not choices:out["source"]="conflict"
            output.append(out)
        for e in batch:
            if e["reviewed"] and e["report_side"] in ("own","opponent") and e["species"] and e["pokemon"]:
                known[norm(e["pokemon"])].add((e["report_side"],e["species"]))
    return output
