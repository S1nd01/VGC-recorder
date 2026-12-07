"""Portable JSON-only reviewed source + annotation package, atomically imported."""
import argparse,sqlite3
from pathlib import Path
from contextlib import closing
from archive import LOCAL,MAX_JSON,decode,encode,digest,require
from archive_integrity import open_readonly
from analyst_archive import DEFAULT,connect,source
from analyst_export import validate as validate_export,check_document,MAX_EXPORT
from analyst_annotations import validate as validate_annotations

MAX_TRANSFER=110_000_000
def document(raw):
    return {"encoding":"utf-8","size":len(raw),"sha256":digest(raw),"json_text":raw.decode("utf-8")}

def build(db,sha,aid):
    raw=source(db,sha)
    exp=db.execute("SELECT export_raw FROM analyst_imports WHERE export_sha256=?",(sha,)).fetchone()[0]
    ann=db.execute("SELECT annotation_raw FROM analyst_annotations WHERE export_sha256=? AND annotation_sha256=?",(sha,aid)).fetchone()
    require(ann is not None,"unknown annotation revision")
    payload={"schema_version":1,"kind":"vgc_analyst_transfer","contains_video":False,"training_eligible":False,
             "export_sha256":sha,"annotation_sha256":aid,"documents":{"export":document(exp),"annotation":document(ann[0])}}
    encoded=encode(payload).encode("utf-8")
    validate(encoded)
    return encoded

def validate(raw):
    require(0<len(raw)<=MAX_TRANSFER,"invalid transfer size")
    obj=decode(raw)
    require(isinstance(obj,dict) and set(obj)=={"schema_version","kind","contains_video","training_eligible","export_sha256","annotation_sha256","documents"} and obj.get("schema_version")==1 and obj.get("kind")=="vgc_analyst_transfer" and obj.get("contains_video") is False and obj.get("training_eligible") is False,"invalid transfer envelope")
    docs=obj["documents"];require(isinstance(docs,dict) and set(docs)=={"export","annotation"},"unexpected transfer documents")
    exp=check_document(docs["export"],MAX_EXPORT);ann=check_document(docs["annotation"],MAX_JSON)
    parts,info=validate_export(exp)
    sha=info["export_sha256"];aid=digest(sha.encode()+b"\n"+ann)
    require(sha==obj["export_sha256"] and aid==obj["annotation_sha256"],"transfer revision mismatch")
    validation=validate_annotations(parts["report"],decode(ann))
    return exp,ann,parts["report"],info,aid,validation

def ingest(db,raw):
    exp,ann,report,info,aid,validation=validate(raw)
    sha=info["export_sha256"]
    # One transaction, not a nested sequence of separately committing import APIs.
    with db:
        cursor=db.execute("INSERT OR IGNORE INTO analyst_imports(export_sha256,match_id,analysis_id,report_sha256,export_raw,report_raw,validation_json) VALUES(?,?,?,?,?,?,?)",
                          (sha,info["match_id"],info["analysis_id"],info["report_sha256"],exp,report,encode(info)))
        added=cursor.rowcount==1
        require(db.execute("SELECT export_raw,report_raw,match_id,analysis_id,report_sha256 FROM analyst_imports WHERE export_sha256=?",(sha,)).fetchone()==
                (exp,report,info["match_id"],info["analysis_id"],info["report_sha256"]),"existing source conflicts")
        cursor=db.execute("INSERT OR IGNORE INTO analyst_annotations(annotation_sha256,export_sha256,annotation_raw,validation_json) VALUES(?,?,?,?)",(aid,sha,ann,encode(validation)))
        annotated=cursor.rowcount==1
        require(db.execute("SELECT export_sha256,annotation_raw FROM analyst_annotations WHERE annotation_sha256=?",(aid,)).fetchone()==(sha,ann),"existing annotation conflicts")
    return {"export_sha256":sha,"annotation_sha256":aid,"source_inserted":added,"annotation_inserted":annotated,"contains_video":False,"training_eligible":False}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--db",type=Path,default=DEFAULT)
    sub=p.add_subparsers(dest="command",required=True)
    q=sub.add_parser("export");q.add_argument("export_sha256");q.add_argument("annotation_sha256");q.add_argument("--output",type=Path,required=True)
    q=sub.add_parser("import");q.add_argument("json",type=Path)
    a=p.parse_args()
    require(a.db.resolve().is_relative_to(LOCAL.resolve()),"local database required")
    if a.command=="export":
        require(a.output.resolve().is_relative_to(LOCAL.resolve()) and not a.output.exists(),"new local output required")
        with closing(open_readonly(a.db)) as db:raw=build(db,a.export_sha256,a.annotation_sha256)
        a.output.parent.mkdir(parents=True,exist_ok=True)
        with a.output.open("xb") as file:file.write(raw)
        print("Saved portable JSON:",a.output)
    else:
        require(a.json.is_file() and a.json.stat().st_size<=MAX_TRANSFER,"bounded transfer required")
        raw=a.json.read_bytes()
        with closing(connect(a.db)) as db:result=ingest(db,raw)
        print(encode(result))
if __name__=="__main__":main()
