"""Separate JSON-only archive: exact imports, immutable annotation revisions, no video."""
import argparse,sqlite3
from pathlib import Path
from contextlib import closing
from archive import LOCAL,MAX_JSON,decode,encode,digest,require
from analyst_export import validate as validate_export,MAX_EXPORT
from analyst_annotations import template,validate as validate_annotations

DEFAULT=LOCAL/"analyst.sqlite3"
def connect(path):
    path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path)
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA synchronous=FULL")
        version=db.execute("PRAGMA user_version").fetchone()[0]
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        require(version in (0,1) and tables<={"analyst_imports","analyst_annotations"},"not an Analyst database")
        with db:
            db.execute("""CREATE TABLE IF NOT EXISTS analyst_imports(
                export_sha256 TEXT PRIMARY KEY,match_id TEXT NOT NULL,analysis_id TEXT,report_sha256 TEXT NOT NULL,
                export_raw BLOB NOT NULL,report_raw BLOB NOT NULL,validation_json TEXT NOT NULL,
                imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
            db.execute("CREATE INDEX IF NOT EXISTS analyst_match_idx ON analyst_imports(match_id,report_sha256)")
            db.execute("""CREATE TABLE IF NOT EXISTS analyst_annotations(
                annotation_sha256 TEXT PRIMARY KEY,export_sha256 TEXT NOT NULL REFERENCES analyst_imports(export_sha256),
                annotation_raw BLOB NOT NULL,validation_json TEXT NOT NULL,imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
            db.execute("PRAGMA user_version=1")
        return db
    except Exception:db.close();raise
def ingest(db,raw):
    parts,info=validate_export(raw);sha=info["export_sha256"]
    with db:
        cursor=db.execute("INSERT OR IGNORE INTO analyst_imports(export_sha256,match_id,analysis_id,report_sha256,export_raw,report_raw,validation_json) VALUES(?,?,?,?,?,?,?)",
                          (sha,info["match_id"],info["analysis_id"],info["report_sha256"],raw,parts["report"],encode(info)))
    return {"export_sha256":sha,"match_id":info["match_id"],"inserted":cursor.rowcount==1,"training_eligible":False}
def source(db,sha):
    row=db.execute("SELECT report_raw,report_sha256,export_raw FROM analyst_imports WHERE export_sha256=?",(sha,)).fetchone()
    require(row is not None,"unknown export")
    require(digest(row[0])==row[1] and digest(row[2])==sha,"archive hash mismatch")
    return row[0]
def annotate(db,sha,raw):
    require(0<len(raw)<=MAX_JSON,"invalid annotation size")
    info=validate_annotations(source(db,sha),decode(raw))
    # Bind annotation bytes to selected export, even if another export has same report.
    aid=digest(sha.encode()+b"\n"+raw)
    with db:
        cursor=db.execute("INSERT OR IGNORE INTO analyst_annotations(annotation_sha256,export_sha256,annotation_raw,validation_json) VALUES(?,?,?,?)",(aid,sha,raw,encode(info)))
    return dict(info,annotation_sha256=aid,inserted=cursor.rowcount==1)
def stats(db):
    return {"exports":db.execute("SELECT COUNT(*) FROM analyst_imports").fetchone()[0],
            "declared_match_ids":db.execute("SELECT COUNT(DISTINCT match_id) FROM analyst_imports").fetchone()[0],
            "report_revisions":db.execute("SELECT COUNT(DISTINCT report_sha256) FROM analyst_imports").fetchone()[0],
            "annotation_revisions":db.execute("SELECT COUNT(*) FROM analyst_annotations").fetchone()[0],
            "training_rows":0,"note":"Declared match IDs are not independently verified unique games. No video identity or training certification."}
def audit(db):
    require(db.execute("PRAGMA quick_check").fetchone()[0]=="ok" and db.execute("PRAGMA foreign_key_check").fetchone() is None,"database integrity failure")
    for sha,match,analysis,rsha,raw,report,validation in db.execute("SELECT export_sha256,match_id,analysis_id,report_sha256,export_raw,report_raw,validation_json FROM analyst_imports"):
        parts,info=validate_export(raw)
        require(sha==info["export_sha256"] and match==info["match_id"] and analysis==info["analysis_id"] and rsha==info["report_sha256"] and report==parts["report"] and decode(validation)==info,"import integrity mismatch")
    for aid,sha,raw,validation in db.execute("SELECT annotation_sha256,export_sha256,annotation_raw,validation_json FROM analyst_annotations"):
        require(aid==digest(sha.encode()+b"\n"+raw) and decode(validation)==validate_annotations(source(db,sha),decode(raw)),"annotation integrity mismatch")
    return dict(stats(db),consistent=True)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--db",type=Path,default=DEFAULT)
    sub=p.add_subparsers(dest="command",required=True)
    q=sub.add_parser("import");q.add_argument("json",type=Path)
    q=sub.add_parser("template");q.add_argument("export_sha256");q.add_argument("--output",type=Path,required=True)
    q=sub.add_parser("annotate");q.add_argument("export_sha256");q.add_argument("json",type=Path)
    sub.add_parser("stats");sub.add_parser("audit")
    q=sub.add_parser("backup");q.add_argument("output",type=Path)
    a=p.parse_args()
    require(a.db.resolve().is_relative_to(LOCAL.resolve()),"database must be local")
    if a.command!="import":require(a.db.is_file(),"existing Analyst database required")
    def load(path,limit):
        require(path.is_file() and path.stat().st_size<=limit,"input too large")
        raw=path.read_bytes();require(len(raw)<=limit,"input too large");return raw
    with closing(connect(a.db)) as db:
        if a.command=="import":result=ingest(db,load(a.json,MAX_EXPORT))
        elif a.command=="annotate":result=annotate(db,a.export_sha256,load(a.json,MAX_JSON))
        elif a.command=="template":
            require(a.output.resolve().is_relative_to(LOCAL.resolve()) and not a.output.exists(),"new local output required")
            a.output.parent.mkdir(parents=True,exist_ok=True)
            with a.output.open("x",encoding="utf-8") as file:file.write(encode(template(source(db,a.export_sha256)))+"\n")
            result={"saved":str(a.output)}
        elif a.command=="stats":result=stats(db)
        elif a.command=="audit":result=audit(db)
        else:
            require(a.output.resolve().is_relative_to(LOCAL.resolve()) and not a.output.exists(),"new local backup required")
            audit(db)
            a.output.parent.mkdir(parents=True,exist_ok=True)
            with a.output.open("xb"):pass
            try:
                with closing(sqlite3.connect(a.output)) as backup:
                    db.backup(backup);result=audit(backup)
            except Exception:
                a.output.unlink(missing_ok=True);raise
    print(encode(result))
if __name__=="__main__":main()
