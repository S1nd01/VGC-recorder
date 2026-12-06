"""Read-only readiness audit; use the existing strict personal decision validator."""
import argparse,sqlite3
from collections import Counter,defaultdict
from contextlib import closing
from pathlib import Path
from archive import LOCAL,MAX_JSON,decode,encode,digest,require
from personal_dataset import validate
from build_dataset import convert_report

def readiness(db,docs=None):
    matches=[];videos=set();issues=[]
    # Audit archive integrity and report digest, not truth of human labels.
    require(db.execute("PRAGMA quick_check").fetchone()[0]=="ok","archive integrity failure")
    for bid,video,sha,raw in db.execute("SELECT bundle_id,video_sha256,report_sha256,report_raw FROM matches ORDER BY bundle_id"):
        require(digest(raw)==sha,"archive report hash mismatch")
        report=decode(raw);events=convert_report(report,report["duration_ms"]);videos.add(video)
        matches.append({"bundle_id":bid,"match_id":report["match_id"],"video_sha256":video,"events":len(events),
                        "reviewed_events":sum(e["reviewed"] for e in events),
                        "unknown_turn":sum(e["turn"] is None for e in events),
                        "reviewed_own_choices":sum(e["reviewed"] and e["report_side"]=="own" and e["species"] is not None and e["turn"] is not None and e["type"] in ("MOVE","SWITCH_IN") for e in events)})
    rows=[];scopes=defaultdict(Counter)
    if docs is None:issues.append("annotations_missing")
    else:
        try:rows=validate(db,docs)
        except (ValueError,TypeError,KeyError,AttributeError) as exc:issues.append("annotations_rejected: "+str(exc))
    for row in rows:scopes[(row["regulation"],row["game_version"])][row["session_id"]]+=1
    summaries=[{"regulation":reg,"game_version":patch,"sessions":dict(sorted(counts.items())),
                "validated_rows":sum(counts.values()),"three_session_minimum":len(counts)>=3}
               for (reg,patch),counts in sorted(scopes.items())]
    if not matches:issues.append("archive_empty")
    if not rows:issues.append("no_validated_decisions")
    if rows and not any(s["three_session_minimum"] for s in summaries):issues.append("same_patch_session_split_missing")
    return {"schema_version":1,"kind":"vgc_dataset_readiness","archive_revisions":len(matches),
            "unique_videos":len(videos),"matches":matches,"validated_rows":len(rows),"scopes":summaries,
            "blockers":issues,"minimum_split_possible":any(s["three_session_minimum"] for s in summaries),
            "note":"Minimum three declared sessions is not evidence of independence, sufficient sample size or model quality. Verify series grouping and permissions. No training or archive mutation."}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--db",type=Path,default=LOCAL/"vgc.sqlite3")
    p.add_argument("--annotations",type=Path);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    require(a.db.is_file() and a.output.resolve().is_relative_to(LOCAL.resolve()) and not a.output.exists(),"existing database and new local output required")
    docs=None
    if a.annotations:
        require(a.annotations.stat().st_size<=MAX_JSON,"annotations too large")
        raw=a.annotations.read_bytes();require(len(raw)<=MAX_JSON,"annotations too large");docs=decode(raw)
    with closing(sqlite3.connect(a.db.resolve().as_uri()+"?mode=ro",uri=True)) as db:result=readiness(db,docs)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf-8") as file:file.write(encode(result)+"\n")
    print(encode({k:result[k] for k in ("unique_videos","validated_rows","blockers","minimum_split_possible")}))
if __name__=="__main__":main()
