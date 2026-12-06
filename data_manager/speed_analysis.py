"""Conditional effective-speed relations from explicitly reviewed move pairs."""
from archive import require,integer
from build_dataset import text_or_none

def analyze_speed(events,pairs):
    require(isinstance(pairs,list) and len(pairs)<=1000,"invalid speed pairs")
    index={e["event_id"]:e for e in events};result=[];seen=set()
    for p in pairs:
        a,b=p.get("earlier_event_id"),p.get("later_event_id")
        require(a in index and b in index and a!=b and (a,b) not in seen,"invalid or duplicate speed pair")
        seen.add((a,b));x,y=index[a],index[b]
        require(all(e["reviewed"] and e["type"]=="MOVE" and e["species"] and e["report_side"] in ("own","opponent") and e["turn"] is not None for e in (x,y)),"reviewed moves with identity and turn required")
        require(x["timestamp_ms"]<y["timestamp_ms"] and x["turn"]==y["turn"] and (x["report_side"],x["species"].casefold())!=(y["report_side"],y["species"].casefold()),"distinct ordered actors in same turn required")
        require(p.get("reviewed") is True and text_or_none(p.get("evidence")),"explicit review evidence required")
        # These are user-reviewed conditions, not inferred from move names or elapsed time.
        priority=p.get("effective_priority")
        require(isinstance(priority,list) and len(priority)==2 and all(integer(v) for v in priority),"two verified effective priorities required")
        require(type(p.get("trick_room")) is bool and type(p.get("order_override_absent")) is bool and type(p.get("speed_context_unchanged")) is bool,"explicit order conditions required")
        usable=priority[0]==priority[1] and p["order_override_absent"] and p["speed_context_unchanged"]
        result.append({"earlier_event_id":a,"later_event_id":b,"turn":x["turn"],
                       "earlier":{"side":x["report_side"],"species":x["species"]},
                       "later":{"side":y["report_side"],"species":y["species"]},
                       "relation":("<=" if p["trick_room"] else ">=") if usable else None,
                       "effective_priority":priority,"trick_room":p["trick_room"],"evidence":p["evidence"],
                       "status":"conditional" if usable else "not_comparable"})
    return {"pairs":result,"note":"Non-strict relations between effective speeds at that moment (ties possible). No base Speed, EVs or exact stat inferred; conditional on reviewed modifiers, priorities and absence of order overrides."}
