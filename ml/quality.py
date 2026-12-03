"""Dataset readiness and simple evaluation baselines. No performance guarantee."""
from collections import defaultdict
from policy import evaluate

def readiness(rows):
    groups=defaultdict(lambda:defaultdict(int))
    for r in rows:groups[(r["regulation"],r["game_version"])][r["tournament_id"]]+=1
    return [{"regulation":k[0],"game_version":k[1],"rows":sum(v.values()),"tournaments":dict(sorted(v.items())),
             "three_tournaments":len(v)>=3} for k,v in sorted(groups.items())]
def baselines(counts,rows,minimum):
    # Random legal uniform expectation, not random sampled evaluation.
    n=len(rows)
    general={k:v for k,v in counts.items() if k.count("|")==1}
    return {"uniform_legal_top1_expected":sum(1/len(set(r["legal_actions"])) for r in rows)/n if n else None,
            "uniform_legal_top3_expected":sum(min(3,len(set(r["legal_actions"])))/len(set(r["legal_actions"])) for r in rows)/n if n else None,
            "regulation_patch_only":evaluate(general,rows,minimum)}
