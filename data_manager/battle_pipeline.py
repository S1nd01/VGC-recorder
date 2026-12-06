"""Integrated offline battle review, with strict source binding and no training promotion."""
import argparse
from pathlib import Path
from archive import LOCAL,MAX_JSON,decode,encode,digest,require
from turn_review import read_report,template as turn_template
from quality_audit import inspect
from battle_identity import suggest
from battle_state import reconstruct
from battle_observations import hp_analysis,activation_candidates
from speed_analysis import analyze_speed
from trace_audit import analyze as audit_trace

def review_template(raw):
    report,events=read_report(raw)
    return {"schema_version":1,"kind":"vgc_battle_review","report_sha256":digest(raw),
            "match_id":report["match_id"],"aliases":[],"speed_pairs":[],
            "event_timeline":[{k:e[k] for k in ("event_id","timestamp_ms","type","pokemon","species","report_side","move","turn","reviewed")} for e in events],
            "note":"Fill aliases and speed pairs only from reviewed video/roster evidence. Does not change events or certify decision labels."}

def run(raw,review=None,trace_raw=None,lexicon=None,phase=None):
    report,events=read_report(raw);sha=digest(raw)
    if review is None:review=review_template(raw)
    require(review.get("schema_version")==1 and review.get("kind")=="vgc_battle_review" and
            review.get("report_sha256")==sha and review.get("match_id")==report["match_id"],"review belongs to another report")
    aliases=review.get("aliases",[]);pairs=review.get("speed_pairs",[])
    require(isinstance(aliases,list) and len(aliases)<=1000,"invalid aliases")
    state=reconstruct(events)
    activation=None;trace_sha=None
    require((trace_raw is None)==(lexicon is None),"trace and activation vocabulary required together")
    if trace_raw is not None:
        trace=decode(trace_raw);audit_trace(trace,report);trace_sha=digest(trace_raw)
        activation=activation_candidates(trace,lexicon)
    hints=turn_template(raw,phase)["phase_hints"] if phase is not None else []
    return {"schema_version":1,"kind":"vgc_battle_analysis","match_id":report["match_id"],"report_sha256":sha,
            "analysis_id":report.get("analysis_id"),"trace_sha256":trace_sha,
            "review_sha256":digest(encode(review).encode("utf-8")),
            "quality":inspect(report),"identity_candidates":suggest(events,aliases),"field":state,
            "hp":hp_analysis(events,state),"activations":activation,"speed":analyze_speed(events,pairs),
            "phase_hints":hints,"training_eligible":False,
            "note":"Post-match diagnostic; source events unchanged. Review in Android/replay, export a new verified ZIP, then use personal_dataset validation. No auto turn numbering, full simulation or win probability."}

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="command",required=True)
    for name in ("template","analyze"):
        q=sub.add_parser(name);q.add_argument("report",type=Path);q.add_argument("--output",type=Path,required=True)
        if name=="analyze":
            for arg in ("review","trace","lexicon","phases"):q.add_argument("--"+arg,type=Path)
    a=p.parse_args()
    require(a.output.resolve().is_relative_to(LOCAL.resolve()) and not a.output.exists(),"new local output required")
    def load(path,limit=MAX_JSON):
        require(path.stat().st_size<=limit,"input too large")
        raw=path.read_bytes();require(len(raw)<=limit,"input too large");return raw
    raw=load(a.report)
    if a.command=="template":result=review_template(raw)
    else:
        def obj(path):return decode(load(path)) if path else None
        result=run(raw,obj(a.review),load(a.trace,2_000_000) if a.trace else None,obj(a.lexicon),obj(a.phases))
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf-8") as file:file.write(encode(result)+"\n")
    print("Saved private diagnostics:",a.output)
if __name__=="__main__":main()
