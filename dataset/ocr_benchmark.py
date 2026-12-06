"""One-to-one temporal event matching against explicitly reviewed gold labels."""
import argparse
import json
from collections import defaultdict
from build_dataset import convert_report, require, read, integer
from pathlib import Path

def signature(e):
    def norm(x):return " ".join((x or "").casefold().split())
    return (e["type"],norm(e["pokemon"]),norm(e["move"]),
            e["hp_percent"] if e["type"]=="HP_OBSERVATION" else None)

def benchmark(candidate,gold,tolerance=1500,details=False):
    require(integer(tolerance) and 0<=tolerance<=10000,"invalid tolerance")
    duration=gold["duration_ms"]
    require(integer(duration) and duration>0,"invalid gold duration")
    pred=convert_report(candidate,duration);truth=convert_report(gold,duration)
    require(truth and all(x["reviewed"] for x in truth),"nonempty fully reviewed gold required")
    require(gold.get("gold_complete") is True,"explicit complete gold annotation required")
    groups=defaultdict(lambda:[[],[]])
    errors=[]
    def issue(kind,p=None,g=None):
        if details:errors.append({"kind":kind,"candidate":p,"gold":g})
    for side,events in enumerate((pred,truth)):
        for event in events:groups[signature(event)][side].append(event)
    totals=defaultdict(lambda:{"tp":0,"fp":0,"fn":0,"turn_correct":0,"turn_compared":0,"side_correct":0,"side_compared":0,"abs_error_ms":0})
    for key,(p,g) in groups.items():
        p.sort(key=lambda e:e["timestamp_ms"]);g.sort(key=lambda e:e["timestamp_ms"])
        a=b=0;r=totals[key[0]]
        while a<len(p) and b<len(g):
            delta=p[a]["timestamp_ms"]-g[b]["timestamp_ms"]
            if delta < -tolerance:r["fp"]+=1;issue("false_positive",p[a]);a+=1
            elif delta > tolerance:r["fn"]+=1;issue("false_negative",g=g[b]);b+=1
            else:
                r["tp"]+=1;r["abs_error_ms"]+=abs(delta)
                if g[b]["turn"] is not None:
                    r["turn_compared"]+=1;r["turn_correct"]+=int(p[a]["turn"]==g[b]["turn"])
                if g[b]["report_side"] is not None:
                    r["side_compared"]+=1;r["side_correct"]+=int(p[a]["report_side"]==g[b]["report_side"])
                if g[b]["turn"] is not None and p[a]["turn"]!=g[b]["turn"]:issue("turn_mismatch",p[a],g[b])
                if g[b]["report_side"] is not None and p[a]["report_side"]!=g[b]["report_side"]:issue("side_mismatch",p[a],g[b])
                a+=1;b+=1
        r["fp"]+=len(p)-a;r["fn"]+=len(g)-b
        for e in p[a:]:issue("false_positive",e)
        for e in g[b:]:issue("false_negative",g=e)
    def metrics(r):
        tp,fp,fn=(r[k] for k in ("tp","fp","fn"))
        return dict(r,precision=tp/(tp+fp) if tp+fp else None,recall=tp/(tp+fn) if tp+fn else None,
                    f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None,
                    mean_abs_time_error_ms=r["abs_error_ms"]/tp if tp else None)
    all_counts={k:sum(r[k] for r in totals.values()) for k in next(iter(totals.values()))}
    result={"tolerance_ms":tolerance,"overall":metrics(all_counts),"by_type":{k:metrics(v) for k,v in sorted(totals.items())},
            "note":"Exact normalized name/move/HP; turn and side scored separately. Match maximizes count in temporal order, not minimum time error."}
    if details:result["errors"]=sorted(errors,key=lambda e:(e["candidate"] or e["gold"])["timestamp_ms"])
    return result
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate",type=Path,required=True);p.add_argument("--gold",type=Path,required=True)
    p.add_argument("--tolerance-ms",type=int,default=1500)
    a=p.parse_args()
    print(json.dumps(benchmark(read(a.candidate),read(a.gold),a.tolerance_ms),indent=2))
if __name__=="__main__":main()
