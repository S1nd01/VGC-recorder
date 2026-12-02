"""Transparent empirical behavior-cloning baseline, not a battle simulator."""
from collections import Counter, defaultdict
from math import isfinite

def keys(row):
    prefix=row["regulation"]+"|"+row["game_version"]
    mon=prefix+"|"+row["species"]
    hp=row["hp_percent"]
    bucket="low" if hp<=25 else "mid" if hp<=60 else "high"
    return [mon+"|"+",".join(sorted(row["opponents"]))+"|"+bucket,mon,prefix]

def fit(rows):
    counts=defaultdict(Counter)
    for row in rows:
        if row["chosen"] not in row["legal_actions"]:
            raise ValueError("chosen action not legal")
        for key in keys(row):
            counts[key][row["chosen"]]+=1
    return {k:dict(v) for k,v in counts.items()}

def rank(counts,row,min_support=5):
    legal=set(row["legal_actions"])
    for level,key in enumerate(keys(row)):
        seen=counts.get(key,{})
        filtered={a:n for a,n in seen.items() if a in legal and n>0}
        total=sum(filtered.values())
        if total>=min_support:
            return {"level":level,"support":total,
                    "actions":[{"action":a,"frequency":n/total,"count":n}
                       for a,n in sorted(filtered.items(),key=lambda x:(-x[1],x[0]))]}
    return None

def evaluate(counts,rows,min_support=5):
    covered=top1=top3=0
    for row in rows:
        pred=rank(counts,row,min_support)
        if pred:
            covered+=1
            labels=[x["action"] for x in pred["actions"]]
            top1+=int(labels[0]==row["chosen"])
            top3+=int(row["chosen"] in labels[:3])
    return {"rows":len(rows),"covered":covered,"coverage":covered/len(rows) if rows else None,
            "top1_all":top1/len(rows) if rows else None,"top3_all":top3/len(rows) if rows else None,
            "top1_covered":top1/covered if covered else None}

def split(rows,validation,test):
    if not validation or not test or set(validation)&set(test):
        raise ValueError("distinct validation and test tournaments required")
    ids={r["tournament_id"] for r in rows}
    if not set(validation+test)<=ids:
        raise ValueError("holdout tournament missing")
    train=[r for r in rows if r["tournament_id"] not in set(validation+test)]
    val=[r for r in rows if r["tournament_id"] in validation]
    tst=[r for r in rows if r["tournament_id"] in test]
    if not all((train,val,tst)):
        raise ValueError("three nonempty tournament-disjoint partitions required")
    return train,val,tst
