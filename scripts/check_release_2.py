"""Validate declared 2.0 recorder/data-manager acceptance of an exact RC APK."""
import argparse,hashlib,json,re
from datetime import date
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def check(data,commit,sha):
    example=json.loads((ROOT/"docs/release_2_acceptance.example.json").read_text(encoding="utf-8"))
    errors=[]
    for key in ("schema_version","scope","version"):
        if data.get(key)!=example[key]:errors.append("invalid "+key)
    if not re.fullmatch(r"[a-f0-9]{40}",commit) or data.get("commit")!=commit:errors.append("commit mismatch")
    if not re.fullmatch(r"[a-f0-9]{64}",sha) or data.get("apk_sha256")!=sha:errors.append("APK hash mismatch")
    for key in ("device","android_version","pc_environment"):
        if not isinstance(data.get(key),str) or not data[key].strip():errors.append("missing "+key)
    try:
        if date.fromisoformat(data.get("tested_on",""))>date.today():errors.append("future test date")
    except (ValueError,TypeError):errors.append("invalid test date")
    checks=data.get("checks");checks=checks if isinstance(checks,dict) else {}
    for key in example["checks"]:
        row=checks.get(key)
        if not isinstance(row,dict) or row.get("passed") is not True or not isinstance(row.get("evidence"),str) or not row["evidence"].strip():
            errors.append("missing pass/evidence: "+key)
    return errors
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--acceptance",type=Path,required=True)
    p.add_argument("--commit",required=True);p.add_argument("--apk",type=Path,required=True);a=p.parse_args()
    if a.acceptance.stat().st_size>1_000_000:p.exit(1,"acceptance file too large\n")
    h=hashlib.sha256()
    with a.apk.open("rb") as file:
        for chunk in iter(lambda:file.read(1024*1024),b""):h.update(chunk)
    errors=check(json.loads(a.acceptance.read_text(encoding="utf-8")),a.commit,h.hexdigest())
    if errors:p.exit(1,"\n".join(errors)+"\n")
    print("Declared RC recorder/data-manager checks complete. Independently verify CI, evidence, approval and signing. AI accuracy and stable release are NOT certified.")
if __name__=="__main__":main()
