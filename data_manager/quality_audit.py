"""Read-only diagnostics and a source-bound, manually annotated OCR benchmark."""
import argparse
from collections import Counter,defaultdict
from pathlib import Path
from archive import LOCAL,MAX_JSON,decode,encode,read_bundle,require,integer
from build_dataset import convert_report,TYPES,text_or_none
from ocr_benchmark import benchmark,signature

DEFAULT_TYPES=["MOVE","FAINT","SWITCH_IN","SWITCH_OUT"]
def inspect(report):
    duration=report["duration_ms"]
    require(integer(duration) and duration>0,"invalid duration")
    events=convert_report(report,duration)
    kinds=Counter(e["type"] for e in events)
    unknown=Counter(e["type"] for e in events if e["turn"] is None)
    pending=Counter(e["type"] for e in events if not e["reviewed"])
    last={};repeat=[];order=[];previous=None;hp=[]
    for e in events:
        # Same displayed name/move/HP with same side and turn. Not proof of a duplicate.
        key=(signature(e),e["report_side"],e["turn"])
        prev=last.get(key)
        if prev is not None and e["timestamp_ms"]-prev["timestamp_ms"]<=5000 and e["type"]!="TURN":
            repeat.append({"previous_event_id":prev["event_id"],"event_id":e["event_id"],"timestamp_ms":e["timestamp_ms"],"type":e["type"]})
        last[key]=e
        t=e["turn"]
        if t is not None:
            if previous is not None and t<previous:order.append(e["event_id"])
            previous=t
        if e["hp_current"] is not None and e["hp_percent"] is not None:
            expected=100*e["hp_current"]/e["hp_max"]
            if abs(expected-e["hp_percent"])>.51:hp.append(e["event_id"])
    n=len(events)
    turns=sorted({e["turn"] for e in events if e["turn"] is not None})
    processed=report.get("frames_processed");missing=report.get("frames_missing")
    frame_fraction=None
    if integer(processed) and integer(missing) and processed>=0 and missing>=0 and processed+missing>0:
        frame_fraction=processed/(processed+missing)
    return {"match_id":report.get("match_id"),"duration_ms":duration,"events":n,
            "by_type":dict(sorted(kinds.items())),"unknown_turn_by_type":dict(sorted(unknown.items())),
            "pending_review_by_type":dict(sorted(pending.items())),"known_turns":turns,
            "explicit_turn_markers":sum(e["type"]=="TURN" and e["turn_source"]=="explicit" for e in events),
            "turn_assignment_fraction":(n-sum(unknown.values()))/n if n else None,
            "unknown_side":sum(e["report_side"] is None for e in events if e["type"]!="TURN"),
            "moves_without_species":sum(e["type"]=="MOVE" and e["species"] is None for e in events),
            "frame_decode_fraction":frame_fraction,"suspected_repeats":repeat,"turn_regressions":order,
            "hp_ratio_disagreements":hp,
            "note":"Diagnostic flags are not measured OCR accuracy. Repeated actions can be legitimate; no automatic removal."}

def gold_template(manifest,report,start,end,types):
    duration=report["duration_ms"]
    require(integer(start) and integer(end) and 0<=start<end<=duration,"invalid review window")
    require(isinstance(types,list) and types and len(types)==len(set(types)) and all(t in TYPES for t in types),"invalid event scope")
    return {"schema_version":2,"platform":"Pokemon Champions","match_id":manifest["match_id"],
            "duration_ms":duration,"video_sha256":manifest["files"]["video.mp4"]["sha256"],
            "review_window":{"start_ms":start,"end_ms":end,"types":types},
            "gold_complete":False,"events":[],
            "note":"Annotate independently from original video. Use absolute timestamps relative to match; end exclusive. Set gold_complete=true only after exhaustive review of selected types in this window."}

def compare(identity,manifest,original,gold,candidate=None,tolerance=1500):
    duration=original["duration_ms"]
    require(gold.get("match_id")==manifest["match_id"] and gold.get("duration_ms")==duration and
            gold.get("video_sha256")==manifest["files"]["video.mp4"]["sha256"],"gold belongs to different video")
    window=gold["review_window"]
    start,end,types=window["start_ms"],window["end_ms"],window["types"]
    gold_template(manifest,original,start,end,types)
    require(gold.get("gold_complete") is True,"review not complete")
    truth=convert_report(gold,duration)
    require(truth and all(start<=e["timestamp_ms"]<end and e["type"] in types and e["reviewed"] and text_or_none(e["evidence"]) for e in truth),
            "nonempty independently reviewed gold with evidence inside scope required")
    if candidate is None:candidate=original
    else:
        require(candidate.get("bundle_id")==identity and candidate.get("match_id")==manifest["match_id"],"PC OCR candidate belongs to different bundle")
    convert_report(candidate,duration)
    scoped=dict(candidate,events=[e for e in candidate["events"] if start<=e["timestamp_ms"]<end and e["type"] in types])
    result=benchmark(scoped,gold,tolerance,details=True)
    # Gold denominator includes misses; matched-only correctness alone hides omissions.
    overall=result["overall"]
    for field in ("turn","side"):
        gold_known=sum(e["turn" if field=="turn" else "report_side"] is not None for e in truth)
        overall[field+"_gold_known"]=gold_known
        overall[field+"_correct_of_all_known"]=overall[field+"_correct"]/gold_known if gold_known else None
    result.update(match_id=manifest["match_id"],video_sha256=gold["video_sha256"],bundle_id=identity,review_window=window,
                  candidate_source="android_bundle" if candidate is original else "pc_ocr")
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    for name in ("inspect","gold-template","compare"):
        q=sub.add_parser(name);q.add_argument("bundle",type=Path);q.add_argument("--output",type=Path,required=True)
        if name=="gold-template":
            q.add_argument("--start-ms",type=int,default=0);q.add_argument("--end-ms",type=int)
            q.add_argument("--types",nargs="+",choices=sorted(TYPES),default=DEFAULT_TYPES)
        elif name=="compare":
            q.add_argument("--gold",type=Path,required=True);q.add_argument("--candidate",type=Path)
            q.add_argument("--tolerance-ms",type=int,default=1500)
    a=p.parse_args()
    require(a.output.resolve().is_relative_to(LOCAL.resolve()) and not a.output.exists(),"new output in data_manager/local required")
    identity,manifest,report,_,_,_=read_bundle(a.bundle)
    def load(path):
        require(path.stat().st_size<=MAX_JSON,"JSON too large")
        return decode(path.read_bytes())
    if a.command=="inspect":
        result=inspect(report);result.update(bundle_id=identity,video_sha256=manifest["files"]["video.mp4"]["sha256"])
    elif a.command=="gold-template":
        result=gold_template(manifest,report,a.start_ms,a.end_ms if a.end_ms is not None else report["duration_ms"],a.types)
    else:result=compare(identity,manifest,report,load(a.gold),load(a.candidate) if a.candidate else None,a.tolerance_ms)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf-8") as file:file.write(encode(result)+"\n")
    print("Saved",a.output)
    if a.command=="inspect":print(encode({k:result[k] for k in ("events","by_type","unknown_turn_by_type","turn_assignment_fraction","frame_decode_fraction")}))
    if a.command=="compare":print(encode(result["overall"]))
if __name__=="__main__":main()
