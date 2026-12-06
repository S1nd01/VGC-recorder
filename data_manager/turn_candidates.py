"""Propose unnumbered selection/execution cycles from validated OCR trace/profile."""
import argparse
from pathlib import Path
from archive import LOCAL,MAX_JSON,decode,encode,digest,require,integer
from diagnostic_bundle import read_pair
from phase_calibration import scan

def propose(trace,profile):
    result=scan(trace,profile)
    intervals=result["intervals"];cycles=[];selection=None;execution=None
    # Merge repeated same-phase runs only conceptually, not into observed evidence.
    # A missing phase or forced replacement can create false/missing cycles.
    def finish():
        if selection and execution:
            cycles.append({"selection_start_ms":selection[0]["start_ms"],
                           "execution_start_ms":execution[0]["start_ms"],
                           "last_execution_end_ms":execution[-1]["end_ms"],
                           "selection_runs":selection,"execution_runs":execution,
                           "turn":None,"review_required":True})
    for interval in intervals:
        if interval["phase_candidate"]=="selection":
            if execution:
                finish();selection=[];execution=None
            if selection is None:selection=[]
            selection.append(interval)
        elif selection:
            if execution is None:execution=[]
            execution.append(interval)
    finish()
    return {"kind":"vgc_turn_cycle_candidates","match_id":trace["match_id"],"analysis_id":trace["analysis_id"],
            "duration_ms":trace["duration_ms"],"cycles":cycles,"omitted_frames":trace["omitted_frames"],
            "note":"Selection/execution cycles are not numbered turns. Forced replacements, missed UI phases and truncated traces may split or merge turns. Verify original video."}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("diagnostics",type=Path)
    p.add_argument("--profile",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    require(a.output.resolve().is_relative_to(LOCAL.resolve()) and not a.output.exists(),"new local output required")
    require(a.profile.stat().st_size<=MAX_JSON,"profile too large")
    raw,meta=read_pair(a.diagnostics);profile=a.profile.read_bytes()
    require(len(profile)<=MAX_JSON,"profile too large")
    result=propose(decode(raw["trace.ocr.json"]),decode(profile))
    result.update(report_sha256=digest(raw["report.json"]),trace_sha256=digest(raw["trace.ocr.json"]),profile_sha256=digest(profile))
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf-8") as file:file.write(encode(result)+"\n")
    print("Candidate cycles:",len(result["cycles"]),"; review required.")
if __name__=="__main__":main()
