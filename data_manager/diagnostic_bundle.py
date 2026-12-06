"""Verify and unpack an Android diagnostic pair without extracting arbitrary ZIP paths."""
import argparse,zipfile
from pathlib import Path
from archive import LOCAL,MAX_JSON,decode,encode,digest,require,integer
from turn_review import read_report
from trace_audit import analyze

LIMITS={"report.json":MAX_JSON,"trace.ocr.json":2_000_000,"manifest.json":65536}
def read_pair(path):
    require(path.is_file() and 0<path.stat().st_size<=sum(LIMITS.values())+65536,"invalid diagnostic ZIP size")
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        require(len(names)==len(set(names)) and set(names) in ({"report.json","trace.ocr.json"},set(LIMITS)),"unexpected diagnostic ZIP entries")
        raw={}
        for name in names:
            info=z.getinfo(name)
            require(not info.is_dir() and 0<info.file_size<=LIMITS[name],"invalid entry size")
            with z.open(info) as stream:
                raw[name]=stream.read(LIMITS[name]+1)
                require(len(raw[name])==info.file_size,"entry length mismatch")
    report,_=read_report(raw["report.json"])
    trace=decode(raw["trace.ocr.json"]);audit=analyze(trace,report)
    require(report.get("sample_interval_ms")==trace["sample_interval_ms"],"sample interval mismatch")
    hashes={name:{"size":len(raw[name]),"sha256":digest(raw[name])} for name in ("report.json","trace.ocr.json")}
    if "manifest.json" in raw:
        m=decode(raw["manifest.json"])
        require(m.get("schema_version")==1 and m.get("kind")=="vgc_diagnostic_bundle" and
                m.get("match_id")==report["match_id"] and m.get("analysis_id")==report["analysis_id"] and
                m.get("files")==hashes,"diagnostic manifest mismatch")
    return raw,{"match_id":report["match_id"],"analysis_id":report["analysis_id"],"files":hashes,
                "manifest_verified":"manifest.json" in raw,"frames":audit["frames"],"omitted_frames":audit["omitted_frames"],
                "clipped_frames":audit["clipped_frames"],"training_eligible":False,
                "note":"Local integrity/run binding only; no video hash or proof of authenticity. Beta pairs without manifest accepted as legacy."}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("zip",type=Path)
    p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    require(a.output.resolve().is_relative_to(LOCAL.resolve()) and not a.output.exists(),"new local directory required")
    raw,result=read_pair(a.zip)
    a.output.mkdir(parents=True,exist_ok=False)
    for name,value in raw.items():
        with (a.output/name).open("xb") as file:file.write(value)
    with (a.output/"verification.json").open("x",encoding="utf-8") as file:file.write(encode(result)+"\n")
    print(encode(result))
if __name__=="__main__":main()
