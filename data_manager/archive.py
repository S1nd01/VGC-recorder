"""Local personal-match archive. No network, automatic deletion or training labels."""
import argparse
import hashlib
import json
import re
import sqlite3
import sys
import zipfile
from contextlib import closing
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"dataset"))
from build_dataset import convert_report, require, integer
LOCAL=ROOT/"data_manager/local"
MAX_JSON=8_000_000
MAX_VIDEO=4_000_000_000
NAMES={"video.mp4","report.json","damage.json"}

def encode(value):
    return json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(",",":"))
def digest(raw):return hashlib.sha256(raw).hexdigest()
def decode(raw):
    def invalid(value):raise ValueError("invalid JSON number: "+value)
    return json.loads(raw,parse_constant=invalid)
def read_bundle(path):
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        require(len(names)==len(set(names)) and set(names)<=NAMES|{"manifest.json"} and {"manifest.json","video.mp4","report.json"}<=set(names),"unexpected or missing bundle entries")
        require(z.getinfo("manifest.json").file_size<=65536,"manifest too large")
        manifest=decode(z.read("manifest.json"))
        require(manifest.get("schema_version")==1 and manifest.get("kind")=="vgc_match_bundle","unsupported bundle")
        match=manifest.get("match_id")
        require(isinstance(match,str) and re.fullmatch(r"match-[A-Za-z0-9_-]+",match),"invalid match ID")
        entries=manifest["files"]
        require(set(entries)==set(names)-{"manifest.json"},"manifest entry mismatch")
        data={}
        for name,meta in entries.items():
            size=meta.get("size");sha=meta.get("sha256")
            require(integer(size) and 0<size<=(MAX_VIDEO if name=="video.mp4" else MAX_JSON),"invalid entry size")
            require(z.getinfo(name).file_size==size and isinstance(sha,str) and re.fullmatch(r"[a-f0-9]{64}",sha),"entry metadata mismatch")
            h=hashlib.sha256();seen=0;parts=[]
            with z.open(name) as stream:
                while chunk:=stream.read(1024*1024):
                    seen+=len(chunk);require(seen<=size,"entry overflow");h.update(chunk)
                    if name!="video.mp4":parts.append(chunk)
            require(seen==size and h.hexdigest()==sha,"checksum mismatch: "+name)
            if name!="video.mp4":data[name]=b"".join(parts)
    report=decode(data["report.json"])
    require(report.get("match_id")==match and integer(report.get("duration_ms")) and 0<report["duration_ms"]<=3600000,"report identity/duration mismatch")
    events=convert_report(report,report["duration_ms"])
    damage=decode(data.get("damage.json",b"[]"))
    require(isinstance(damage,list) and all(isinstance(d,dict) and isinstance(d.get("scenario"),dict) and isinstance(d.get("result"),dict) and isinstance(d.get("event"),dict) for d in damage),"invalid damage records")
    # Manifest hash is deterministic across ZIP metadata; duplicate bytes are idempotent.
    identity=digest(json.dumps(manifest,sort_keys=True,separators=(",",":")).encode())
    return identity,manifest,report,events,damage,data

def connect(path):
    path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path)
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA synchronous=FULL")
        version=db.execute("PRAGMA user_version").fetchone()[0]
        require(version in (0,1),"unsupported database version")
        if version==0:
            db.executescript("""
            BEGIN;
            CREATE TABLE IF NOT EXISTS matches(
                bundle_id TEXT PRIMARY KEY, match_id TEXT NOT NULL, video_sha256 TEXT NOT NULL,
                report_sha256 TEXT NOT NULL, duration_ms INTEGER NOT NULL,
                manifest_json TEXT NOT NULL, report_raw BLOB NOT NULL, damage_raw BLOB,
                imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS matches_video ON matches(video_sha256);
            CREATE TABLE IF NOT EXISTS events(
                bundle_id TEXT NOT NULL REFERENCES matches(bundle_id), event_id TEXT NOT NULL,
                timestamp_ms INTEGER NOT NULL, turn INTEGER, kind TEXT NOT NULL,
                species TEXT, pokemon TEXT, move TEXT, side TEXT, reviewed INTEGER NOT NULL,
                hp_percent INTEGER, payload_json TEXT NOT NULL,
                PRIMARY KEY(bundle_id,event_id)
            );
            CREATE INDEX IF NOT EXISTS events_kind ON events(kind,reviewed);
            CREATE TABLE IF NOT EXISTS damage_scenarios(
                bundle_id TEXT NOT NULL REFERENCES matches(bundle_id), scenario_index INTEGER NOT NULL,
                payload_json TEXT NOT NULL, PRIMARY KEY(bundle_id,scenario_index)
            );
            CREATE TABLE IF NOT EXISTS facts(
                bundle_id TEXT NOT NULL REFERENCES matches(bundle_id), fact_index INTEGER NOT NULL,
                subject TEXT NOT NULL, attribute TEXT NOT NULL, value_json TEXT NOT NULL,
                provenance TEXT NOT NULL, evidence TEXT NOT NULL,
                PRIMARY KEY(bundle_id,fact_index)
            );
            PRAGMA user_version=1;
            COMMIT;
            """)
        return db
    except Exception:
        db.close();raise

def ingest(db,path):
    identity,m,r,events,damage,data=read_bundle(path)
    with db:
        cursor=db.execute("INSERT OR IGNORE INTO matches(bundle_id,match_id,video_sha256,report_sha256,duration_ms,manifest_json,report_raw,damage_raw) VALUES(?,?,?,?,?,?,?,?)",
            (identity,m["match_id"],m["files"]["video.mp4"]["sha256"],m["files"]["report.json"]["sha256"],r["duration_ms"],encode(m),data["report.json"],data.get("damage.json")))
        if cursor.rowcount:
            db.executemany("INSERT INTO events VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                [(identity,e["event_id"],e["timestamp_ms"],e["turn"],e["type"],e["species"],e["pokemon"],e["move"],e["report_side"],int(e["reviewed"]),e["hp_percent"],encode(e)) for e in events])
            db.executemany("INSERT INTO damage_scenarios VALUES(?,?,?)",[(identity,i,encode(d)) for i,d in enumerate(damage)])
    return {"bundle_id":identity,"match_id":m["match_id"],"inserted":bool(cursor.rowcount),"events":len(events),
            "reviewed_events":sum(e["reviewed"] for e in events),"unknown_turns":sum(e["turn"] is None for e in events),
            "damage_scenarios":len(damage),"training_rows":0,"note":"Video verified, not copied into database. Keep original bundle until review."}

def add_facts(db,bundle,items):
    """Manual observations or explicitly conditional calculations; never inferred from action order."""
    require(isinstance(items,list) and 0<len(items)<=1000,"facts array required")
    require(db.execute("SELECT 1 FROM matches WHERE bundle_id=?",(bundle,)).fetchone(),"unknown bundle")
    validated=[]
    for f in items:
        subject=f["subject"];attr=f["attribute"];value=f["value"];source=f["provenance"];evidence=f["evidence"]
        require(isinstance(subject,str) and 0<len(subject.strip())<=120 and isinstance(evidence,str) and 0<len(evidence.strip())<=2000,"subject/evidence required")
        require(attr in ("item","ability","speed","speed_range","speed_order","regulation","game_version","result","field_state"),"unsupported fact")
        require(source in ("observed","manual_verified","conditional_calculation"),"explicit provenance required")
        if attr=="speed":require(integer(value) and value>0,"positive speed required")
        elif attr=="speed_range":require(isinstance(value,list) and len(value)==2 and all(integer(v) for v in value) and 0<value[0]<=value[1],"invalid speed range")
        else:require(isinstance(value,str) and 0<len(value.strip())<=500,"text fact required")
        validated.append((subject,attr,encode(value),source,evidence))
    with db:
        index=db.execute("SELECT COALESCE(MAX(fact_index),-1)+1 FROM facts WHERE bundle_id=?",(bundle,)).fetchone()[0]
        db.executemany("INSERT INTO facts VALUES(?,?,?,?,?,?,?)",[(bundle,index+i,*v) for i,v in enumerate(validated)])
    return len(validated)

def stats(db):
    result={t:db.execute("SELECT COUNT(*) FROM "+t).fetchone()[0] for t in ("matches","events","damage_scenarios","facts")}
    result["unique_video_hashes"]=db.execute("SELECT COUNT(DISTINCT video_sha256) FROM matches").fetchone()[0]
    result["reviewed_events"]=db.execute("SELECT COUNT(*) FROM events WHERE reviewed=1").fetchone()[0]
    result["unknown_turns"]=db.execute("SELECT COUNT(*) FROM events WHERE turn IS NULL").fetchone()[0]
    result["database_bytes"]=db.execute("PRAGMA page_count").fetchone()[0]*db.execute("PRAGMA page_size").fetchone()[0]
    result["training_rows"]=0
    return result

def export_structured(db,output):
    # All revisions preserved; downstream training must deduplicate and explicitly validate decisions.
    with output.open("x",encoding="utf-8") as out:
        for bundle,match,raw,damage in db.execute("SELECT bundle_id,match_id,report_raw,damage_raw FROM matches ORDER BY bundle_id"):
            facts=[{"subject":s,"attribute":a,"value":decode(v),"provenance":p,"evidence":e}
                   for s,a,v,p,e in db.execute("SELECT subject,attribute,value_json,provenance,evidence FROM facts WHERE bundle_id=? ORDER BY fact_index",(bundle,))]
            out.write(encode({"kind":"personal_observations","bundle_id":bundle,"match_id":match,"report":decode(raw),
                              "damage_scenarios":decode(damage or b"[]"),"facts":facts,"training_eligible":False})+"\n")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",type=Path,default=LOCAL/"vgc.sqlite3")
    sub=p.add_subparsers(dest="command",required=True)
    imp=sub.add_parser("import");imp.add_argument("bundle",type=Path)
    sub.add_parser("stats")
    fact=sub.add_parser("facts");fact.add_argument("bundle_id");fact.add_argument("json",type=Path)
    exp=sub.add_parser("export");exp.add_argument("output",type=Path)
    backup=sub.add_parser("backup");backup.add_argument("output",type=Path)
    a=p.parse_args()
    require(a.db.resolve().is_relative_to(LOCAL.resolve()),"database must be inside data_manager/local")
    with closing(connect(a.db)) as db:
        if a.command=="import":result=ingest(db,a.bundle)
        elif a.command=="stats":result=stats(db)
        elif a.command=="facts":result={"facts_added":add_facts(db,a.bundle_id,decode(a.json.read_bytes()))}
        else:
            require(a.output.resolve().is_relative_to(LOCAL.resolve()) and not a.output.exists(),"new output in data_manager/local required")
            a.output.parent.mkdir(parents=True,exist_ok=True)
            if a.command=="export":export_structured(db,a.output)
            else:
                with a.output.open("xb"):pass
                with closing(sqlite3.connect(a.output)) as destination:db.backup(destination)
            result={"output":str(a.output)}
        print(json.dumps(result,indent=2,ensure_ascii=False))
if __name__=="__main__":main()
