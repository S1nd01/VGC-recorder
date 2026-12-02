"""Descriptive predecision state; no learned value or win probability."""
def summarize(state):
    def team(key):
        slots=state.get(key,[])
        hp=[x.get("hp_percent") for x in slots]
        known=[x for x in hp if type(x) is int and 0<=x<=100]
        return {"known_slots":len(known),"low_hp_slots":sum(0<x<=25 for x in known),
                "mean_visible_hp":sum(known)/len(known) if known else None}
    return {"own":team("own_active"),"opponent":team("opponent_active"),
            "weather":state.get("weather"),"terrain":state.get("terrain"),
            "note":"Visible active HP only; not a position value or win chance."}
