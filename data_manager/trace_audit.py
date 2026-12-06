"""Inspect opt-in Android OCR text without assigning numbered turns."""
import argparse
from collections import Counter
from pathlib import Path
from archive import LOCAL,decode,encode,require,integer

def analyze(trace,report=None):
    require(trace.get("schema_version")==1 and trace.get("kind")=="vgc_ocr_trace","unsupported trace")
    match=trace["match_id"];analysis=trace["analysis_id"]
    require(isinstance(match,str) and match and isinstance(analysis,str) and analysis,"missing identity")
    duration=trace["duration_ms"];step=trace["sample_interval_ms"]
    require(integer(duration) and 0<duration<=3600000 and step==1000,"invalid timing")
    if report is not None:
        require(report.get("match_id")==match and report.get("analysis_id")==analysis and report.get("duration_ms")==duration and report.get("ocr_trace_requested") is True,"trace/report mismatch")
    rows=trace["frames"]
    require(isinstance(rows,list) and len(rows)<=3600,"invalid frame array")
    counts=Counter();first={};last={};decoded=empty=clipped=0
    for i,frame in enumerate(rows):
        ts=frame["timestamp_ms"];lines=frame["lines"]
        require(integer(ts) and ts==i*step and ts<duration,"invalid timestamp")
        require(type(frame["decoded"]) is bool and type(frame["clipped"]) is bool,"invalid flags")
        require(isinstance(lines,list) and len(lines)<=80 and all(isinstance(s,str) and len(s)<=240 for s in lines),"invalid text rows")
        require(frame["decoded"] or not lines,"text in missing frame")
        decoded+=frame["decoded"];clipped+=frame["clipped"]
        empty+=frame["decoded"] and not lines
        for line in {" ".join(x.casefold().split()) for x in lines if x.strip()}:
            counts[line]+=1;first.setdefault(line,ts);last[line]=ts
    omitted=trace["omitted_frames"]
    require(integer(omitted) and omitted>=0 and len(rows)+omitted==(duration+step-1)//step,"incomplete trace coverage")
    require(trace["clipped_frames"]==clipped and trace["truncated"]==(omitted>0 or clipped>0),"inconsistent truncation")
    return {"match_id":match,"analysis_id":analysis,"report_bound":report is not None,"frames":len(rows),
            "decoded":decoded,"decoded_without_text":empty,"omitted_frames":omitted,"clipped_frames":clipped,
            "unique_lines":len(counts),"frequent_lines":[{"line":line,"frames":n,"first_ms":first[line],"last_ms":last[line]} for line,n in counts.most_common(100)],
            "note":"Private text. Frequent lines are candidates for manual phase calibration, not evidence of turn boundaries."}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("trace",type=Path)
    p.add_argument("--report",type=Path);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    require(a.trace.stat().st_size<=2_000_000,"trace too large")
    require(a.output.resolve().is_relative_to(LOCAL.resolve()) and not a.output.exists(),"new local output required")
    report=None
    if a.report:
        require(a.report.stat().st_size<=8_000_000,"report too large");report=decode(a.report.read_bytes())
    result=analyze(decode(a.trace.read_bytes()),report)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf-8") as file:file.write(encode(result)+"\n")
    print("Saved private diagnostics:",a.output)
if __name__=="__main__":main()
