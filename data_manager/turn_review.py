"""Independent, hash-bound manual turn review; candidates never assign turns."""
import argparse,copy
from pathlib import Path
from archive import LOCAL,MAX_JSON,decode,encode,digest,require,integer
from build_dataset import convert_report,text_or_none

def read_report(raw):
    report=decode(raw)
    require(isinstance(report,dict),"report object required")
    duration=report.get("duration_ms")
    require(integer(duration) and 0<duration<=3600000,"invalid duration")
    match=report.get("match_id")
    require(isinstance(match,str) and match.startswith("match-"),"match ID required")
    return report,convert_report(report,duration)

def template(raw,phase=None):
    report,events=read_report(raw)
    sha=digest(raw);duration=report["duration_ms"]
    hints=[]
    if phase is not None:
        require(report.get("analysis_id") and phase.get("kind")=="vgc_phase_candidates" and
                phase.get("report_sha256")==sha and phase.get("match_id")==report["match_id"] and
                phase.get("analysis_id")==report["analysis_id"] and phase.get("duration_ms")==duration,
                "phase candidates do not belong to exact report/run")
        intervals=phase.get("intervals")
        require(isinstance(intervals,list) and len(intervals)<=3600,"invalid candidate intervals")
        previous=None;end_previous=0
        for row in intervals:
            start,end,p=row["start_ms"],row["end_ms"],row["phase_candidate"]
            require(integer(start) and integer(end) and end_previous<=start<end<=duration and
                    p in ("selection","execution") and row.get("turn") is None and row.get("review_required") is True,
                    "invalid candidate interval")
            # A return to selection after execution is a review hint, not proof of a new turn.
            if p=="selection" and (previous is None or previous["phase_candidate"]=="execution"):
                hints.append({"selection_start_ms":start,"selection_end_ms":end,
                              "previous_execution_end_ms":previous["end_ms"] if previous else None,
                              "turn":None,"review_required":True})
            previous=row;end_previous=end
    return {"schema_version":1,"kind":"vgc_turn_review","match_id":report["match_id"],
            "analysis_id":report.get("analysis_id"),"report_sha256":sha,"duration_ms":duration,
            "phase_hints":hints,"windows":[],
            "event_timeline":[{k:e[k] for k in ("event_id","timestamp_ms","type","pokemon","move","turn","reviewed")} for e in events],
            "note":"Review original video. Add windows with start_ms, end_ms (exclusive), turn, reviewed:true and evidence. Hints are not verified boundaries. Leave uncertain ranges empty. No automatic numbering."}

def apply(raw,review):
    report,events=read_report(raw)
    require(review.get("schema_version")==1 and review.get("kind")=="vgc_turn_review","unsupported review")
    expected=template(raw)
    require(all(review.get(k)==expected[k] for k in ("match_id","analysis_id","report_sha256","duration_ms")),"review belongs to different report")
    windows=review.get("windows")
    require(isinstance(windows,list) and 0<len(windows)<=1000,"reviewed windows required")
    previous_end=0;previous_turn=0
    for w in windows:
        start,end,turn=w.get("start_ms"),w.get("end_ms"),w.get("turn")
        require(integer(start) and integer(end) and 0<=previous_end<=start<end<=report["duration_ms"],"windows must be ordered and nonoverlapping")
        require(integer(turn) and turn>previous_turn,"turn numbers must strictly increase")
        require(w.get("reviewed") is True and text_or_none(w.get("evidence")),"manual review and evidence required")
        previous_end=end;previous_turn=turn
    revised=copy.deepcopy(report);assignments=[];skipped=[];i=0
    for e in events:
        ts=e["timestamp_ms"]
        while i<len(windows) and ts>=windows[i]["end_ms"]:i+=1
        if i>=len(windows):break
        w=windows[i]
        if ts<w["start_ms"]:continue
        require(e["turn"] is None or e["turn"]==w["turn"],"review conflicts with existing turn: "+e["event_id"])
        if e["turn"] is not None:continue
        if e["reviewed"]:
            skipped.append(e["event_id"]);continue
        row=revised["events"][int(e["event_id"][1:])]
        row["turn"]=w["turn"];row["turn_source"]="manual_interval"
        # Confirm timing only. Never mark the move/species/side itself as reviewed.
        assignments.append({"event_id":e["event_id"],"turn":w["turn"],"evidence":w["evidence"]})
    turns=[e["turn"] for e in convert_report(revised,report["duration_ms"]) if e["turn"] is not None]
    require(all(a<=b for a,b in zip(turns,turns[1:])),"result contains regressive turns")
    revised["turn_review"]={"source_report_sha256":expected["report_sha256"],"review_sha256":digest(encode(review).encode("utf-8")),
                            "assignments":assignments,"skipped_reviewed_events":skipped,
                            "note":"Derived report; original unchanged. Assigned turn only; event review flags unchanged."}
    return revised

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="command",required=True)
    for name in ("template","apply"):
        q=sub.add_parser(name);q.add_argument("report",type=Path);q.add_argument("--output",type=Path,required=True)
        if name=="template":q.add_argument("--phases",type=Path)
        else:q.add_argument("--review",type=Path,required=True)
    a=p.parse_args()
    require(a.output.resolve().is_relative_to(LOCAL.resolve()) and not a.output.exists(),"new local output required")
    def load(path):
        require(path.stat().st_size<=MAX_JSON,"input too large")
        raw=path.read_bytes();require(len(raw)<=MAX_JSON,"input too large")
        return raw
    raw=load(a.report)
    if a.command=="template":result=template(raw,decode(load(a.phases)) if a.phases else None)
    else:result=apply(raw,decode(load(a.review)))
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf-8") as file:file.write(encode(result)+"\n")
    print("Saved",a.output)
    if a.command=="apply":print("Turn assignments:",len(result["turn_review"]["assignments"]),"; event review status unchanged.")
if __name__=="__main__":main()
