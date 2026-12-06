"""Read-only comparison of two OCR reports of the same declared match; not accuracy."""
import argparse
from pathlib import Path
from collections import Counter
from archive import LOCAL,MAX_JSON,decode,encode,digest,require,integer
from build_dataset import convert_report
from quality_audit import inspect
from ocr_benchmark import signature
from video_ocr import selection_counter

def compare_reports(before,after,tolerance=1500):
    require(integer(tolerance) and 0<=tolerance<=10000,"invalid tolerance")
    match=before.get("match_id");duration=before.get("duration_ms")
    require(isinstance(match,str) and match.startswith("match-") and match==after.get("match_id"),"different match IDs")
    require(integer(duration) and duration>0 and duration==after.get("duration_ms"),"different duration")
    a=convert_report(before,duration);b=convert_report(after,duration)
    def summary(report,events):
        result=inspect(report)
        result["selection_counter_candidates"]=sum(e["type"]=="HP_OBSERVATION" and selection_counter(e["pokemon"] or "",(e["hp_percent"],e["hp_current"],e["hp_max"])) for e in events)
        result["electro_bal_candidates"]=sum(e["type"]=="MOVE" and (e["move"] or "").casefold()=="electro bal" for e in events)
        result["combined_sendout_candidates"]=sum(e["type"]=="SWITCH_IN" and " and " in (e["pokemon"] or "").casefold() for e in events)
        return result
    old=summary(before,a);new=summary(after,b)
    # One-to-one chronological matching on exact normalized event signature.
    from collections import defaultdict
    groups=defaultdict(lambda:[[],[]])
    for i,events in enumerate((a,b)):
        for e in events:groups[signature(e)][i].append(e)
    removed=[];added=[];changed=[];matched=0
    for left,right in groups.values():
        i=j=0
        while i<len(left) and j<len(right):
            x,y=left[i],right[j];delta=y["timestamp_ms"]-x["timestamp_ms"]
            if delta>tolerance:removed.append(x);i+=1
            elif delta< -tolerance:added.append(y);j+=1
            else:
                matched+=1
                fields=[k for k in ("turn","report_side","species","reviewed","hp_current","hp_max","target","target_species") if x[k]!=y[k]]
                if fields:changed.append({"before":x,"after":y,"changed_fields":fields})
                i+=1;j+=1
        removed.extend(left[i:]);added.extend(right[j:])
    by_time=lambda e:e["timestamp_ms"]
    return {"match_id":match,"duration_ms":duration,"tolerance_ms":tolerance,"before":old,"after":new,
            "event_count_delta":len(b)-len(a),"matched":matched,"only_before":sorted(removed,key=by_time),
            "only_after":sorted(added,key=by_time),"changed":sorted(changed,key=lambda x:by_time(x["before"])),
            "note":"Same declared match ID and duration do not prove same video. Exact signature matching, not ground truth or OCR accuracy. Manual edits also affect results."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--before",type=Path,required=True);p.add_argument("--after",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True);p.add_argument("--tolerance-ms",type=int,default=1500)
    a=p.parse_args()
    require(a.output.resolve().is_relative_to(LOCAL.resolve()) and not a.output.exists(),"new output in data_manager/local required")
    def load(path):
        require(path.stat().st_size<=MAX_JSON,"report too large")
        return path.read_bytes()
    old,new=load(a.before),load(a.after)
    result=compare_reports(decode(old),decode(new),a.tolerance_ms)
    result.update(before_sha256=digest(old),after_sha256=digest(new))
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf-8") as file:file.write(encode(result)+"\n")
    print(encode({"before_events":result["before"]["events"],"after_events":result["after"]["events"],
                  "matched":result["matched"],"only_before":len(result["only_before"]),"only_after":len(result["only_after"]),
                  "changed":len(result["changed"]),"note":result["note"]}))
if __name__=="__main__":main()
