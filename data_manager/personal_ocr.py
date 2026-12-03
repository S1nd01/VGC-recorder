"""Reanalyze an exported personal video on PC; candidate phase changes never assign turns."""
import argparse,hashlib,shutil,tempfile,zipfile
from pathlib import Path
from archive import LOCAL,read_bundle,require,integer,encode,decode,MAX_JSON
from video_ocr import extract

class PhaseObserver:
    def __init__(self,markers,step,stable_frames=2):
        require(isinstance(markers,dict) and set(markers)=={"selection","execution"},"two calibrated phase marker lists required")
        require(integer(stable_frames) and 2<=stable_frames<=5,"invalid stability threshold")
        self.markers={}
        for phase,lines in markers.items():
            require(isinstance(lines,list) and 1<=len(lines)<=30 and all(isinstance(s,str) and 1<=len(s.strip())<=180 for s in lines),"invalid marker text")
            self.markers[phase]={" ".join(s.casefold().split()) for s in lines}
        require(not self.markers["selection"]&self.markers["execution"],"ambiguous phase vocabulary")
        self.step=step;self.threshold=stable_frames;self.last=None;self.pending=None;self.count=0;self.first=None;self.stable=None;self.hints=[]
    def __call__(self,ts,lines):
        if self.last is not None and ts-self.last!=self.step:
            self.pending=None;self.count=0;self.stable=None
        self.last=ts
        observed={" ".join(s.casefold().split()) for s in (lines or [])}
        phases=[k for k,markers in self.markers.items() if markers&observed]
        phase=phases[0] if len(phases)==1 else None
        if phase is None:
            self.pending=None;self.count=0;self.stable=None;return
        if phase!=self.pending:self.pending=phase;self.count=1;self.first=ts
        else:self.count+=1
        if self.count==self.threshold and phase!=self.stable:
            self.stable=phase
            self.hints.append({"timestamp_ms":self.first,"confirmed_at_ms":ts,"phase_candidate":phase,
                               "matched_lines":sorted(self.markers[phase]&observed),"turn":None,"review_required":True})

def analyze(bundle,profile,step,language):
    require(profile.get("schema_version")==1 and profile.get("example_only") is not True,"calibrate profile first")
    identity,manifest,report,_,_,_=read_bundle(bundle)
    observer=PhaseObserver(profile["phase_markers"],step,profile.get("stable_frames",2))
    LOCAL.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=LOCAL) as tmp:
        video=Path(tmp)/"video.mp4";digest=hashlib.sha256();size=0;meta=manifest["files"]["video.mp4"]
        require(shutil.disk_usage(tmp).free>=meta["size"]+64*1024*1024,"insufficient temporary space")
        with zipfile.ZipFile(bundle) as z,z.open("video.mp4") as source,video.open("xb") as out:
            while chunk:=source.read(1024*1024):
                size+=len(chunk);require(size<=meta["size"],"video length changed");digest.update(chunk);out.write(chunk)
        require(size==meta["size"] and digest.hexdigest()==meta["sha256"],"video changed after verification")
        entry={"start_ms":0,"end_ms":report["duration_ms"],"source_id":"personal:"+identity}
        result=extract(video,entry,0,step,profile["regions"],language,observer)
    result["match_id"]=manifest["match_id"]
    result["bundle_id"]=identity
    result["phase_candidates"]=observer.hints
    result["note"]="OCR and phase candidates only; no automatic turn numbering or training labels."
    return result

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("bundle",type=Path)
    p.add_argument("--profile",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    p.add_argument("--step-ms",type=int,default=1000);p.add_argument("--language",choices=["eng","ita","eng+ita"],default="eng")
    p.add_argument("--authorized",action="store_true");a=p.parse_args()
    require(a.authorized,"confirm authorization to process the personal video")
    require(a.output.resolve().is_relative_to(LOCAL.resolve()) and not a.output.exists(),"new local output required")
    require(a.profile.stat().st_size<=MAX_JSON,"profile too large")
    result=analyze(a.bundle,decode(a.profile.read_bytes()),a.step_ms,a.language)
    with a.output.open("x",encoding="utf-8") as file:file.write(encode(result))
    print("OCR candidates saved; original archive unchanged")
if __name__=="__main__":main()
