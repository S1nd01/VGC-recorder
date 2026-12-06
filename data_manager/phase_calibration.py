"""Calibrate exact OCR phase markers from reviewed Android traces; never number turns."""
import argparse
from collections import Counter
from pathlib import Path
from archive import LOCAL,MAX_JSON,decode,encode,digest,require,integer
from trace_audit import analyze

PHASES=("selection","execution","other")
def normalized(s):
    return " ".join(s.casefold().split())

def eligible(frame):
    return frame["decoded"] and not frame["clipped"]

def lines(frame):
    return {normalized(s) for s in frame["lines"] if s.strip()}

def template(trace,trace_hash):
    return {"schema_version":1,"kind":"vgc_phase_labels","match_id":trace["match_id"],
            "analysis_id":trace["analysis_id"],"trace_sha256":trace_hash,
            "duration_ms":trace["duration_ms"],"windows":[],
            "note":"Independently review original video. Add nonoverlapping windows with start_ms, end_ms (exclusive), phase (selection/execution/other), evidence and reviewed:true. Do not label ambiguous frames."}

def labels_for(trace,trace_hash,labels):
    require(labels.get("schema_version")==1 and labels.get("kind")=="vgc_phase_labels","unsupported labels")
    expected=template(trace,trace_hash)
    require(all(labels.get(k)==expected[k] for k in ("match_id","analysis_id","trace_sha256","duration_ms")),"labels not bound to this trace")
    windows=labels.get("windows")
    require(isinstance(windows,list) and 0<len(windows)<=3600,"review windows required")
    result={};end_previous=0
    for w in sorted(windows,key=lambda w:w["start_ms"]):
        start,end=w["start_ms"],w["end_ms"]
        require(integer(start) and integer(end) and end_previous<=start<end<=trace["duration_ms"],"invalid or overlapping review windows")
        require(w.get("phase") in PHASES and w.get("reviewed") is True and isinstance(w.get("evidence"),str) and w["evidence"].strip(),"reviewed phase and evidence required")
        end_previous=end
        # Align to sample timestamps, not inferred video intervals.
        for frame in trace["frames"]:
            ts=frame["timestamp_ms"]
            if start<=ts<end:result[ts]=w["phase"]
    require(result,"no stored samples in review windows")
    return result

def discover(trace,trace_hash,labels,min_frames=2):
    require(integer(min_frames) and 2<=min_frames<=100,"invalid minimum support")
    known=labels_for(trace,trace_hash,labels)
    counts={p:Counter() for p in PHASES};totals=Counter()
    for frame in trace["frames"]:
        p=known.get(frame["timestamp_ms"])
        if p is None or not eligible(frame):continue
        totals[p]+=1
        counts[p].update(s for s in lines(frame) if len(s)<=180)
    require(all(totals[p]>=min_frames for p in PHASES),"review at least the minimum eligible frames in selection, execution and other")
    result={}
    for p in PHASES[:2]:
        candidates=[]
        for s,n in counts[p].items():
            if n>=min_frames and all(counts[q][s]==0 for q in PHASES if q!=p):
                candidates.append({"line":s,"frames":n,"fraction_of_reviewed_phase":n/totals[p]})
        result[p]=sorted(candidates,key=lambda x:(-x["frames"],x["line"]))[:30]
    return {"kind":"vgc_phase_marker_suggestions","match_id":trace["match_id"],"analysis_id":trace["analysis_id"],
            "trace_sha256":trace_hash,"eligible_reviewed_frames":dict(totals),"suggestions":result,
            "note":"Sample-exclusive exact lines, not validated universal markers. May include private text, player names or move names. Manually choose stable UI labels only; verify on a separate match."}

def scan(trace,profile):
    require(profile.get("schema_version")==1 and profile.get("example_only") is not True,"calibrated profile required")
    stable=profile.get("stable_frames",2)
    require(integer(stable) and 2<=stable<=5,"invalid stability threshold")
    raw=profile.get("phase_markers")
    require(isinstance(raw,dict) and set(raw)==set(PHASES[:2]),"selection and execution markers required")
    markers={}
    for p,values in raw.items():
        require(isinstance(values,list) and 1<=len(values)<=30 and all(isinstance(s,str) and 1<=len(s.strip())<=180 for s in values),"invalid marker list")
        markers[p]={normalized(s) for s in values}
    require(not markers["selection"]&markers["execution"],"ambiguous profile")
    step=trace["sample_interval_ms"]
    rows=[];runs=[];pending=[];phase=None
    def flush():
        if phase is not None and len(pending)>=stable:
            for r in pending:r["phase_candidate"]=phase
            runs.append({"start_ms":pending[0]["timestamp_ms"],
                         "end_ms":min(trace["duration_ms"],pending[-1]["timestamp_ms"]+step),
                         "phase_candidate":phase,"samples":len(pending),"turn":None,"review_required":True})
    for frame in trace["frames"]:
        observed=lines(frame) if eligible(frame) else set()
        hits={p:sorted(v&observed) for p,v in markers.items()}
        active=[p for p,v in hits.items() if v]
        p=active[0] if len(active)==1 else None
        row={"timestamp_ms":frame["timestamp_ms"],"phase_candidate":"unknown","matched_lines":hits}
        rows.append(row)
        if p!=phase:
            flush();pending=[];phase=p
        if p is not None:pending.append(row)
    flush()
    counts=Counter(r["phase_candidate"] for r in rows)
    return {"kind":"vgc_phase_candidates","match_id":trace["match_id"],"analysis_id":trace["analysis_id"],
            "duration_ms":trace["duration_ms"],"stored_frames":len(rows),"omitted_frames":trace["omitted_frames"],
            "counts":dict(counts),"intervals":runs,"samples":rows,
            "note":"Unknown includes ambiguous, clipped, missing and unstable samples. Omitted frames not classified. Intervals are candidates only; no turn numbering or report mutation."}

def evaluate(trace,trace_hash,labels,result):
    known=labels_for(trace,trace_hash,labels)
    predicted={r["timestamp_ms"]:r["phase_candidate"] for r in result["samples"]}
    matrix={p:{q:0 for q in ("selection","execution","unknown")} for p in PHASES}
    for ts,p in known.items():matrix[p][predicted[ts]]+=1
    per={}
    for p in PHASES[:2]:
        tp=matrix[p][p];fp=sum(matrix[q][p] for q in PHASES if q!=p);fn=sum(matrix[p].values())-tp
        per[p]={"tp":tp,"fp":fp,"fn":fn,"precision":tp/(tp+fp) if tp+fp else None,
                "recall":tp/(tp+fn) if tp+fn else None,"f1":2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None}
    return {"reviewed_stored_samples":len(known),"confusion":matrix,"by_phase":per,
            "note":"Frame-level metrics on declared review windows. Unknown counts as missed selection/execution. Not turn accuracy; not independent validation unless profile was fixed before this match."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    for name in ("template","discover","scan"):
        q=sub.add_parser(name);q.add_argument("trace",type=Path);q.add_argument("--report",type=Path,required=True)
        q.add_argument("--output",type=Path,required=True)
        if name=="discover":
            q.add_argument("--labels",type=Path,required=True);q.add_argument("--min-frames",type=int,default=2)
        elif name=="scan":
            q.add_argument("--profile",type=Path,required=True);q.add_argument("--labels",type=Path)
    a=p.parse_args()
    require(a.output.resolve().is_relative_to(LOCAL.resolve()) and not a.output.exists(),"new local output required")
    def load(path,limit=MAX_JSON):
        require(path.stat().st_size<=limit,"input too large")
        raw=path.read_bytes();require(len(raw)<=limit,"input too large")
        return raw
    raw=load(a.trace,2_000_000);trace=decode(raw);trace_hash=digest(raw);report_raw=load(a.report)
    analyze(trace,decode(report_raw))
    if a.command=="template":result=template(trace,trace_hash)
    elif a.command=="discover":result=discover(trace,trace_hash,decode(load(a.labels)),a.min_frames)
    else:
        profile_raw=load(a.profile)
        result=scan(trace,decode(profile_raw))
        result["profile_sha256"]=digest(profile_raw)
        if a.labels:result["evaluation"]=evaluate(trace,trace_hash,decode(load(a.labels)),result)
    result["trace_sha256"]=trace_hash;result["report_sha256"]=digest(report_raw)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf-8") as file:file.write(encode(result)+"\n")
    print("Saved private phase diagnostics:",a.output)
if __name__=="__main__":main()
