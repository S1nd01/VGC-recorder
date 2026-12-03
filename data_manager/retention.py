"""Issue a local, unsigned receipt after explicit review and independent DB backup."""
import argparse,json,sqlite3
from pathlib import Path
from contextlib import closing
from archive import LOCAL,connect,require,decode,encode,digest

def receipt(db,backup,bundle,reviewed):
    require(reviewed is True,"explicit review confirmation required")
    require(db.execute("PRAGMA quick_check").fetchone()[0]=="ok","archive integrity failure")
    require(backup.execute("PRAGMA quick_check").fetchone()[0]=="ok","backup integrity failure")
    sql="SELECT manifest_json,report_raw,damage_raw FROM matches WHERE bundle_id=?"
    row=db.execute(sql,(bundle,)).fetchone()
    require(row is not None and backup.execute(sql,(bundle,)).fetchone()==row,"exact revision not in backup")
    for table in ("events","damage_scenarios","facts"):
        q="SELECT * FROM "+table+" WHERE bundle_id=? ORDER BY 2"
        require(db.execute(q,(bundle,)).fetchall()==backup.execute(q,(bundle,)).fetchall(),"backup missing "+table)
    manifest=decode(row[0]);files=manifest["files"]
    require(digest(row[1])==files["report.json"]["sha256"],"report integrity failure")
    require((row[2] is None and "damage.json" not in files) or
            (row[2] is not None and digest(row[2])==files["damage.json"]["sha256"]),"damage integrity failure")
    return {"schema_version":1,"kind":"vgc_retention_receipt","bundle_id":bundle,"match_id":manifest["match_id"],
            "files":files,"review_confirmed":True,"backup_verified":True,
            "note":"Unsigned local receipt; owner must verify provenance and accept irreversible video loss."}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("bundle_id")
    p.add_argument("--db",type=Path,default=LOCAL/"vgc.sqlite3")
    p.add_argument("--backup",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    p.add_argument("--reviewed",action="store_true");a=p.parse_args()
    require(a.db.is_file() and a.backup.is_file() and a.db.resolve()!=a.backup.resolve(),"separate existing archive and backup required")
    require(a.output.resolve().is_relative_to(LOCAL.resolve()),"output must be local")
    with closing(connect(a.db)) as db,closing(sqlite3.connect(a.backup.resolve().as_uri()+"?mode=ro",uri=True)) as backup:
        result=receipt(db,backup,a.bundle_id,a.reviewed)
    with a.output.open("x",encoding="utf-8") as file:file.write(encode(result))
    print("Receipt created. Keep independent backup; no video was deleted.")
if __name__=="__main__":main()
