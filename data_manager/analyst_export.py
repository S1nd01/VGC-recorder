"""Validate JSON-only Analyst snapshots and legacy reports. No video or database writes."""
import argparse,re
from pathlib import Path
from archive import LOCAL,MAX_JSON,decode,encode,digest,require,integer
from turn_review import read_report
from trace_audit import analyze
from quality_audit import inspect

MAX_EXPORT=40_000_000
LIMITS={"report":MAX_JSON,"damage":MAX_JSON,"ocr_trace":2_000_000}

def check_document(doc,limit):
    require(isinstance(doc,dict) and set(doc)=={"encoding","size","sha256","json_text"} and doc["encoding"]=="utf-8" and isinstance(doc["json_text"],str),"invalid document envelope")
    raw=doc["json_text"].encode("utf-8")
    require(integer(doc["size"]) and 0<len(raw)==doc["size"]<=limit and digest(raw)==doc["sha256"],"document size/hash mismatch")
    return raw

def validate(raw):
    require(0<len(raw)<=MAX_EXPORT,"invalid export size")
    obj=decode(raw);require(isinstance(obj,dict),"JSON object required")
    meta=None;trace=None
    if obj.get("kind")=="vgc_analyst_export":
        require(obj.get("schema_version")==1 and obj.get("contains_video") is False and obj.get("training_eligible") is False,"unsupported Analyst envelope")
        docs=obj.get("documents")
        require(isinstance(docs,dict) and "report" in docs and set(docs)<=set(LIMITS),"unexpected documents")
        parts={key:check_document(doc,LIMITS[key]) for key,doc in docs.items()}
        report,events=read_report(parts["report"])
        require(all(obj.get(k)==report.get(k) for k in ("match_id","platform","analysis_id","duration_ms")),"export/report mismatch")
        meta=obj.get("metadata")
        require(isinstance(meta,dict) and set(meta)=={"source","regulation","game_version","result"} and meta["source"]=="user_declared","invalid metadata")
        require(all(meta[k] is None or isinstance(meta[k],str) and 0<len(meta[k].strip())<=80 for k in ("regulation","game_version")) and meta["result"] in (None,"win","loss","draw"),"invalid match metadata")
        if "damage" in parts:
            rows=decode(parts["damage"])
            require(isinstance(rows,list) and all(isinstance(d,dict) and all(isinstance(d.get(k),dict) for k in ("event","scenario","result")) for d in rows),"invalid damage scenarios")
        if "ocr_trace" in parts:
            trace=analyze(decode(parts["ocr_trace"]),report)
            require(report.get("sample_interval_ms")==decode(parts["ocr_trace"])["sample_interval_ms"],"trace sample interval mismatch")
        legacy=False
    else:
        require(len(raw)<=MAX_JSON,"legacy report too large")
        report,events=read_report(raw);parts={"report":raw};legacy=True
    require(re.fullmatch(r"match-[A-Za-z0-9_-]+",report["match_id"]) is not None,"invalid match ID")
    ids=set();missing=0;contexts=0
    deleted=report.get("deleted_events",[])
    require(isinstance(deleted,list) and len(deleted)<=100000 and all(isinstance(d,dict) and d.get("source")=="manual_delete" and isinstance(d.get("event"),dict) for d in deleted),"invalid deletion history")
    for e in report["events"]+[d["event"] for d in deleted]:
        uid=e.get("event_uid")
        if uid is None:missing+=1
        else:
            require(isinstance(uid,str) and re.fullmatch(r"[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}",uid) is not None and uid not in ids,"invalid or duplicate event UID")
            ids.add(uid)
        require(e.get("event_source") in (None,"ocr","manual","legacy_unknown"),"invalid event source")
        origin=e.get("original_event")
        require(origin is None or isinstance(origin,dict) and "original_event" not in origin,"invalid original event")
        context=e.get("competitive_context")
        if context is not None:
            require(isinstance(context,dict) and set(context)=={"source","item_observed","ability_observed","effective_speed","field_state","evidence"} and context["source"]=="user_declared","invalid competitive context")
            require(isinstance(context["evidence"],str) and 0<len(context["evidence"].strip())<=2000,"competitive context evidence required")
            for k,limit in (("item_observed",100),("ability_observed",100),("field_state",500)):
                require(context[k] is None or isinstance(context[k],str) and 0<len(context[k].strip())<=limit,"invalid context text")
            require(context["effective_speed"] is None or integer(context["effective_speed"]) and context["effective_speed"]>0,"invalid exact speed")
            require(any(context[k] is not None for k in ("item_observed","ability_observed","effective_speed","field_state")),"empty competitive context")
            contexts+=1
    quality=inspect(report)
    return parts,{"schema_version":1,"kind":"vgc_analyst_validation","match_id":report["match_id"],
        "analysis_id":report.get("analysis_id"),"report_sha256":digest(parts["report"]),"export_sha256":digest(raw),
        "legacy_report":legacy,"metadata":meta,"event_uids":len(ids),"events_without_uid":missing,"quality":quality,
        "deleted_events":len(deleted),"competitive_contexts_including_deleted":contexts,
        "documents":{k:{"size":len(v),"sha256":digest(v)} for k,v in parts.items()},
        "ocr_trace_present":trace is not None,"training_eligible":False,
        "note":"Structural validation, not proof of authenticity, completeness, match uniqueness or accuracy. User-declared metadata is not independently verified. Existing training IDs are report-local indices; event_uid is stable within a revised analysis, not across reanalysis."}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("json",type=Path);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    require(a.json.is_file() and a.json.stat().st_size<=MAX_EXPORT,"input too large")
    require(a.output.resolve().is_relative_to(LOCAL.resolve()) and not a.output.exists(),"new local directory required")
    parts,info=validate(a.json.read_bytes())
    a.output.mkdir(parents=True,exist_ok=False)
    filenames={"report":"report.json","damage":"damage.json","ocr_trace":"trace.ocr.json"}
    for key,raw in parts.items():
        with (a.output/filenames[key]).open("xb") as file:file.write(raw)
    with (a.output/"validation.json").open("x",encoding="utf-8") as file:file.write(encode(info)+"\n")
    print(encode({k:info[k] for k in ("match_id","legacy_report","event_uids","events_without_uid","ocr_trace_present","training_eligible")}))
if __name__=="__main__":main()
