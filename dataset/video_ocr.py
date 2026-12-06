"""Offline candidate OCR for a locally authorized video segment. FFmpeg + Tesseract."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from build_dataset import ROOT, require, read, integer
from annotator_core import clean_entry, atomic_write

NAME=r"([\w][\w .:'’♀♂-]{0,47}?)"
RULES=[
 ("MOVE",re.compile(r"^"+NAME+r"\s+(?:used|ha usato|usa)\s+(.{1,65}?)[!.]?$",re.I)),
 ("FAINT",re.compile(r"^"+NAME+r"\s+(?:fainted|è esausto|è esausta|va KO)[!.]?$",re.I)),
 ("SWITCH_IN",re.compile(r"^(?:Go[!,]?|Vai[!,]?)\s+"+NAME+r"[!.]?$",re.I)),
 ("SWITCH_IN",re.compile(r"^.{1,48}?\s+(?:sent out|manda in campo|ha mandato in campo)\s+"+NAME+r"[!.]?$",re.I)),
 ("SWITCH_OUT",re.compile(r"^"+NAME+r"[,!]?\s+(?:come back|rientra)[!.]?$",re.I)),
 ("HP_OBSERVATION",re.compile(r"^"+NAME+r"\s+(\d{1,4}\s*/\s*\d{1,4}|\d{1,3}\s*%)$",re.I))]
TURN=re.compile(r"^(?:turn|turno)\s*[:#]?\s*(\d{1,3})[!.]?$",re.I)
def hp(raw):
    s=raw.replace(" ","")
    if s.endswith("%"):
        n=int(s[:-1]);return (n,None,None) if 0<=n<=100 else None
    a,b=map(int,s.split("/"))
    return (int(100*a/b+0.5),a,b) if b>0 and 0<=a<=b else None

def normalize_move(raw):
    clean=raw.strip().rstrip("!.|")
    return "Electro Ball" if clean.casefold() in ("electro bal","electro ball") else clean

def selection_counter(name,reading):
    return reading is not None and reading[2]==4 and (name.strip().casefold() in ("assault vest","assaut vest","eassault vest") or re.fullmatch(r"[0-9]+",name.strip()) is not None)

class Parser:
    def __init__(self):
        self.turn=None;self.seen={};self.last=-1
    def ingest(self,ts,lines):
        require(integer(ts) and ts>=0 and ts>=self.last,"nonmonotonic frame")
        self.last=ts
        lines=list(dict.fromkeys(" ".join(x.split()) for x in lines if 0<len(x.strip())<=180))
        markers={int(m[1]) for x in lines if (m:=TURN.fullmatch(x)) and int(m[1])>0}
        observed=next(iter(markers)) if len(markers)==1 else None
        valid=observed is not None and (self.turn is None or observed>=self.turn)
        if valid and observed!=self.turn:self.turn=observed;self.seen.clear()
        effective=self.turn if not markers or valid else None
        source="explicit" if valid else "last_seen" if effective is not None else "unknown"
        result=[];self.seen={k:v for k,v in self.seen.items() if ts-v<=2500}
        for line in lines:
            m=TURN.fullmatch(line)
            if m:
                if not valid:continue
                kind="TURN";name=move=side=None;reading=None
            else:
                found=next(((k,m) for k,r in RULES if (m:=r.fullmatch(line))),None)
                if found is None:continue
                kind,m=found;name=m[1].strip()
                prefix=re.match(r"^(?:the opposing|opposing|il nemico|l'avversario)\s+",name,re.I)
                side="opponent" if prefix else None
                if prefix:name=name[prefix.end():]
                if kind=="SWITCH_IN" and not prefix and re.match(r"^(?:go[!,]?|vai[!,]?)\s+",line,re.I):side="own"
                move=normalize_move(m[2]) if kind=="MOVE" else None
                reading=hp(m[2]) if kind=="HP_OBSERVATION" else None
                if kind=="HP_OBSERVATION" and (reading is None or selection_counter(name,reading)):continue
            pair=re.split(r"\s+and\s+",name,flags=re.I) if kind=="SWITCH_IN" else [name]
            names=pair if len(pair)==2 and all(pair) and pair[0]!=pair[1] else [name]
            for label in names:
                key=(effective,kind,(label or "").casefold(),(move or "").casefold(),side,reading)
                prev=self.seen.get(key);self.seen[key]=ts
                if prev is not None and ts-prev<=2500:continue
                result.append({"timestamp_ms":ts,"turn":effective,"type":kind,"pokemon":label,"species":None,
                    "move":move,"side":side,"hp_percent":reading[0] if reading else None,
                    "hp_current":reading[1] if reading else None,"hp_max":reading[2] if reading else None,
                    "review_required":True,"turn_source":source,"evidence":line})
        return result

def crop_filter(region):
    require(isinstance(region,list) and len(region)==4 and all(type(v) in (float,int) for v in region),"region x,y,w,h required")
    x,y,w,h=region
    require(0<=x<1 and 0<=y<1 and w>0 and h>0 and x+w<=1.000001 and y+h<=1.000001,"region outside frame")
    return f"crop=iw*{w}:ih*{h}:iw*{x}:ih*{y},scale=1600:-2,format=gray"
def run(cmd,timeout=60):
    return subprocess.run(cmd,check=True,capture_output=True,timeout=timeout)
def extract(video,entry,offset,step,regions,lang,frame_observer=None):
    require(integer(offset) and offset>=0 and integer(step) and 500<=step<=5000,"invalid offset/step")
    start=entry["start_ms"]-offset;duration=entry["end_ms"]-entry["start_ms"]
    require(start>=0 and 0<duration<=3600000,"segment outside supported range")
    require(video.is_file(),"local file missing")
    for exe in ("ffmpeg","ffprobe","tesseract"):require(shutil.which(exe),exe+" missing from PATH")
    probe=json.loads(run(["ffprobe","-v","error","-show_entries","format=duration","-of","json",str(video)]).stdout)
    require(start+duration<=float(probe["format"]["duration"])*1000+1,"segment exceeds video duration")
    require(1<=len(regions)<=6,"one to six calibrated regions")
    filters=[crop_filter(r) for r in regions]
    parser=Parser();events=[];missed=0;frames=0
    with tempfile.TemporaryDirectory() as tmp:
        image=Path(tmp)/"frame.png"
        cache={};ocr_calls=cache_hits=region_failures=0
        for ts in range(0,duration,step):
            lines=[];success=False
            for filt in filters:
                try:
                    image.unlink(missing_ok=True)
                    run(["ffmpeg","-nostdin","-loglevel","error","-ss",f"{(start+ts)/1000:.3f}","-i",str(video),
                         "-frames:v","1","-vf",filt,"-y",str(image)])
                    if not image.is_file():region_failures+=1;continue
                    fingerprint=hashlib.sha256(image.read_bytes()).digest()
                    previous=cache.get(filt)
                    if previous is not None and previous[0]==fingerprint:
                        txt=previous[1];cache_hits+=1
                    else:
                        ocr_calls+=1
                        txt=run(["tesseract",str(image),"stdout","-l",lang,"--psm","6"],30).stdout.decode("utf-8",errors="replace")
                        cache[filt]=(fingerprint,txt)
                    lines.extend(txt.splitlines());success=True
                except (subprocess.CalledProcessError,subprocess.TimeoutExpired):region_failures+=1;continue
            if frame_observer is not None:frame_observer(ts,lines if success else None)
            if success:frames+=1;events.extend(parser.ingest(ts,lines))
            else:missed+=1
            if (frames+missed)%20==0:print(f"{ts}/{duration} ms",flush=True)
    require(frames>0,"no readable frames; check tools, video and language pack")
    return {"schema_version":2,"platform":"Pokemon Champions","duration_ms":duration,"sample_interval_ms":step,
            "frames_processed":frames,"frames_missing":missed,"ocr_calls":ocr_calls,"ocr_cache_hits":cache_hits,"region_failures":region_failures,"status":"needs_review","events":events,
            "ocr_engine":"tesseract","regions":regions,"source_id":entry["source_id"],"segment_start_ms":entry["start_ms"]}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("catalog","entry","video","output"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--offset-ms",type=int,default=0);p.add_argument("--step-ms",type=int,default=1000)
    p.add_argument("--regions",type=Path);p.add_argument("--language",choices=["eng","ita","eng+ita"],default="eng")
    a=p.parse_args()
    require(a.output.resolve().is_relative_to((ROOT/"annotations/local").resolve()),"output must be local annotations")
    require(not a.output.exists(),"output already exists")
    entry=read(a.entry);clean_entry(read(a.catalog),entry)
    regions=read(a.regions) if a.regions else [[0,0,1,1]]
    report=extract(a.video.resolve(),entry,a.offset_ms,a.step_ms,regions,a.language)
    atomic_write(a.output,report)
    print(f"{len(report['events'])} candidates; all require human review")
if __name__=="__main__":main()
