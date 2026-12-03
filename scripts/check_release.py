"""Local release acceptance gate. Never certifies tests or signs/publishes an APK."""
import argparse
import hashlib
import json
import re
from datetime import date
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def check(data,commit,digest):
    example=json.loads((ROOT/"docs/release_acceptance.example.json").read_text(encoding="utf-8"))
    errors=[]
    if data.get("schema_version")!=1 or data.get("scope")!="recorder":errors.append("unsupported acceptance scope")
    if not re.fullmatch(r"[a-f0-9]{40}",commit) or data.get("commit")!=commit:errors.append("exact commit mismatch")
    if not re.fullmatch(r"[a-f0-9]{64}",digest) or data.get("apk_sha256")!=digest:errors.append("APK checksum mismatch")
    for key in ("device","android_version"):
        if not isinstance(data.get(key),str) or not data[key].strip():errors.append("missing "+key)
    try:date.fromisoformat(data.get("tested_on",""))
    except (ValueError,TypeError):errors.append("missing or invalid test date")
    checks=data.get("checks")
    if not isinstance(checks,dict):checks={}
    for key in example["checks"]:
        if checks.get(key) is not True:errors.append("not passed: "+key)
    return errors
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--acceptance",type=Path,required=True)
    p.add_argument("--commit",required=True)
    p.add_argument("--apk",type=Path,required=True)
    a=p.parse_args()
    digest=hashlib.sha256()
    with a.apk.open("rb") as file:
        for chunk in iter(lambda:file.read(1024*1024),b""):digest.update(chunk)
    errors=check(json.loads(a.acceptance.read_text(encoding="utf-8")),a.commit,digest.hexdigest())
    if errors:p.exit(1,"\n".join(errors)+"\n")
    print("Declared recorder acceptance complete for exact candidate. Verify CI, signing and approval separately. ML remains experimental.")
if __name__=="__main__":main()
