"""Read-only archive consistency and logical backup comparison. Never restores or deletes."""
import argparse,sqlite3,json,re,hashlib
from pathlib import Path
from contextlib import closing
from archive import LOCAL,decode,encode,digest,require,MAX_JSON
from build_dataset import convert_report

TABLES={"matches":"bundle_id","events":"bundle_id,event_id","damage_scenarios":"bundle_id,scenario_index","facts":"bundle_id,fact_index"}
def audit(db):
    require(db.execute("PRAGMA user_version").fetchone()[0]==1,"unsupported archive schema")
    require(db.execute("PRAGMA quick_check").fetchone()[0]=="ok","SQLite integrity failure")
    require(db.execute("PRAGMA foreign_key_check").fetchone() is None,"orphan archive records")
    count=events_count=0;videos=set()
    for bid,match,video,sha,duration,manifest_raw,raw,damage in db.execute("SELECT bundle_id,match_id,video_sha256,report_sha256,duration_ms,manifest_json,report_raw,damage_raw FROM matches"):
        require(isinstance(raw,bytes) and len(raw)<=MAX_JSON and digest(raw)==sha,"report hash mismatch: "+bid)
        m=decode(manifest_raw);files=m["files"]
        require(m.get("schema_version")==1 and m.get("kind")=="vgc_match_bundle" and m.get("match_id")==match and
                digest(json.dumps(m,sort_keys=True,separators=(",",":")).encode())==bid,"manifest identity mismatch: "+bid)
        require(files["report.json"]=={"size":len(raw),"sha256":sha} and files["video.mp4"]["sha256"]==video and re.fullmatch(r"[a-f0-9]{64}",video),"manifest file mismatch: "+bid)
        require((damage is None and "damage.json" not in files) or
                (isinstance(damage,bytes) and len(damage)<=MAX_JSON and files.get("damage.json")=={"size":len(damage),"sha256":digest(damage)}),"damage hash mismatch: "+bid)
        report=decode(raw);require(report.get("match_id")==match,"report identity mismatch")
        expected=convert_report(report,duration)
        cursor=db.execute("SELECT event_id,timestamp_ms,turn,kind,species,pokemon,move,side,reviewed,hp_percent,payload_json FROM events WHERE bundle_id=? ORDER BY event_id",(bid,))
        for e in sorted(expected,key=lambda x:x["event_id"]):
            want=(e["event_id"],e["timestamp_ms"],e["turn"],e["type"],e["species"],e["pokemon"],e["move"],e["report_side"],int(e["reviewed"]),e["hp_percent"])
            actual=cursor.fetchone()
            require(actual is not None and actual[:-1]==want and decode(actual[-1])==e,"event index mismatch: "+bid)
        require(cursor.fetchone() is None,"extra event index: "+bid)
        saved=decode(damage or b"[]");require(isinstance(saved,list),"invalid damage array")
        cursor=db.execute("SELECT scenario_index,payload_json FROM damage_scenarios WHERE bundle_id=? ORDER BY scenario_index",(bid,))
        for i,row in enumerate(saved):
            actual=cursor.fetchone()
            require(actual is not None and actual[0]==i and decode(actual[1])==row,"damage index mismatch: "+bid)
        require(cursor.fetchone() is None,"extra damage index: "+bid)
        count+=1;events_count+=len(expected);videos.add(video)
    return {"archive_revisions":count,"unique_videos":len(videos),"events":events_count,
            "facts":db.execute("SELECT COUNT(*) FROM facts").fetchone()[0],"consistent":True,
            "note":"Logical consistency only. Video bytes are not retained, and facts/manual labels are not independently validated."}

def compare(db,backup):
    left=audit(db);right=audit(backup)
    for table,order in TABLES.items():
        a=db.execute("SELECT * FROM "+table+" ORDER BY "+order)
        b=backup.execute("SELECT * FROM "+table+" ORDER BY "+order)
        while True:
            x,y=a.fetchone(),b.fetchone()
            require(x==y,"backup differs in "+table)
            if x is None:break
    return {"archive":left,"backup":right,"exact_logical_copy":True,
            "note":"Exact current archive contents including facts. Not proof of independent physical storage, future availability or recovery of videos."}

def open_readonly(path):
    require(path.is_file(),"existing database required")
    db=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)
    db.execute("BEGIN")
    return db

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--db",type=Path,default=LOCAL/"vgc.sqlite3")
    p.add_argument("--backup",type=Path);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    require(a.output.resolve().is_relative_to(LOCAL.resolve()) and not a.output.exists(),"new local output required")
    with closing(open_readonly(a.db)) as db:
        if a.backup:
            require(a.backup.is_file() and not a.db.samefile(a.backup),"separate backup required")
            with closing(open_readonly(a.backup)) as backup:result=compare(db,backup)
        else:result=audit(db)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf-8") as file:file.write(encode(result)+"\n")
    print(encode(result))
if __name__=="__main__":main()
