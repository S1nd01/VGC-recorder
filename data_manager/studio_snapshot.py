"""Build the JSON-only Studio read model; annotations and inferred candidates stay separate."""
import argparse,re
from pathlib import Path
from contextlib import closing
from archive import LOCAL,MAX_JSON,decode,encode,digest,require,integer
from archive_integrity import open_readonly
from analyst_archive import DEFAULT,source
from analyst_export import validate as validate_export
from analyst_annotations import validate as validate_annotations
from battle_pipeline import run
from turn_candidates import propose

CONDITIONS={"tailwind","reflect","light_screen","aurora_veil","safeguard","mist","sticky_web","stealth_rock","spikes","toxic_spikes","trick_room","gravity","weather","terrain"}
def norm(s):return " ".join(s.casefold().split())
def condition_candidates(trace,profile):
    require(profile.get("schema_version")==1 and profile.get("example_only") is not True,"calibrated field profile required")
    rules=profile.get("rules");require(isinstance(rules,list) and 0<len(rules)<=200,"invalid condition rules")
    index={}
    for rule in rules:
        line=rule.get("line");condition=rule.get("condition");side=rule.get("side");value=rule.get("value")
        require(isinstance(line,str) and 0<len(line.strip())<=240 and condition in CONDITIONS,"invalid condition marker")
        require(side in (None,"own","opponent"),"invalid condition side")
        if condition in ("weather","terrain"):
            require(side is None and (value is None or isinstance(value,str) and 0<len(value.strip())<=100),"invalid weather/terrain value")
        else:
            require(type(value) is bool,"boolean condition value required")
            if condition in ("trick_room","gravity"):require(side is None,"global condition has no side")
        key=norm(line);require(key not in index,"ambiguous field rule");index[key]=rule
    candidates=[];previous=set()
    for frame in trace["frames"]:
        current=set()
        if frame["decoded"] and not frame["clipped"]:
            for line in frame["lines"]:
                key=norm(line)
                if key not in index or key in current:continue
                current.add(key)
                if key in previous:continue
                r=index[key]
                candidates.append({"timestamp_ms":frame["timestamp_ms"],"condition":r["condition"],"side":r["side"],"value":r["value"],"evidence":line,"turn":None,"review_required":True})
        previous=current
    return {"candidates":candidates,"note":"Exact calibrated OCR message candidates only. No duration countdown, persistence or inferred absence."}

def explicit_turn_markers(trace):
    # Only explicit, unambiguous consecutive labels. Never count cycles as turns.
    previous=None;last=None;result=[]
    for frame in trace["frames"]:
        numbers=set()
        if frame["decoded"] and not frame["clipped"]:
            for line in frame["lines"]:
                m=re.fullmatch(r"(?:turn|turno)\s*[:#]?\s*([1-9]\d{0,2})[.!]?",line.strip(),re.I)
                if m:numbers.add(int(m.group(1)))
        current=next(iter(numbers)) if len(numbers)==1 else None
        if current is not None and current==previous and (last is None or current>last):
            result.append({"timestamp_ms":frame["timestamp_ms"],"turn_candidate":current,
                           "source":"explicit_ocr_two_frames","review_required":True})
            last=current
        previous=current
    return result

def build(db,sha,annotation_id=None,phase_profile=None,field_profile=None,activation_lexicon=None):
    raw=source(db,sha)
    row=db.execute("SELECT export_raw FROM analyst_imports WHERE export_sha256=?",(sha,)).fetchone()
    parts,info=validate_export(row[0]);require(parts["report"]==raw,"archive report mismatch")
    report=decode(raw);annotation=None;annotation_info=None
    if annotation_id:
        r=db.execute("SELECT annotation_raw FROM analyst_annotations WHERE annotation_sha256=? AND export_sha256=?",(annotation_id,sha)).fetchone()
        require(r is not None and digest(sha.encode()+b"\n"+r[0])==annotation_id,"annotation revision mismatch")
        annotation=decode(r[0]);annotation_info=validate_annotations(raw,annotation)
    trace_raw=parts.get("ocr_trace")
    require(trace_raw is not None or all(x is None for x in (phase_profile,field_profile,activation_lexicon)),"OCR trace required for profiles")
    trace=decode(trace_raw) if trace_raw else None
    analysis=run(raw,trace_raw=trace_raw if activation_lexicon is not None else None,lexicon=activation_lexicon)
    candidates={"explicit_turn_markers":explicit_turn_markers(trace) if trace is not None else None,
                "turn_cycles":propose(trace,phase_profile) if phase_profile is not None else None,
                "conditions":condition_candidates(trace,field_profile) if field_profile is not None else None}
    # Preserve the event objects including UID, provenance and context; never fill unknown fields.
    timeline=sorted(report["events"],key=lambda e:e["timestamp_ms"])
    return {"schema_version":1,"kind":"vgc_studio_snapshot","match_id":info["match_id"],"export_sha256":sha,
            "report_sha256":info["report_sha256"],"annotation_sha256":annotation_id,"duration_ms":report["duration_ms"],
            "metadata":info["metadata"],"timeline":timeline,"deleted_events":report.get("deleted_events",[]),
            "annotations":annotation,"annotation_validation":annotation_info,
            "damage_scenarios":decode(parts["damage"]) if "damage" in parts else [],
            "diagnostics":analysis,"ocr_candidates":candidates,
            "profile_hashes":{k:digest(encode(v).encode()) for k,v in (("phase",phase_profile),("field",field_profile),("activation",activation_lexicon)) if v is not None},
            "trace_sha256":digest(trace_raw) if trace_raw else None,"contains_video":False,"training_eligible":False,
            "note":"Derived display model, not an import revision or training set. Original exact bytes remain in archive. Candidates never overwrite annotated state."}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("export_sha256");p.add_argument("--db",type=Path,default=DEFAULT)
    p.add_argument("--annotation");p.add_argument("--phase-profile",type=Path);p.add_argument("--field-profile",type=Path)
    p.add_argument("--activation-lexicon",type=Path);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    require(a.output.resolve().is_relative_to(LOCAL.resolve()) and not a.output.exists(),"new local output required")
    def load(path):
        if path is None:return None
        require(path.stat().st_size<=MAX_JSON,"profile too large");raw=path.read_bytes()
        require(len(raw)<=MAX_JSON,"profile too large");return decode(raw)
    with closing(open_readonly(a.db)) as db:
        result=build(db,a.export_sha256,a.annotation,load(a.phase_profile),load(a.field_profile),load(a.activation_lexicon))
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf-8") as file:file.write(encode(result)+"\n")
    print("Saved Studio snapshot:",a.output)
if __name__=="__main__":main()
