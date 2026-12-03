"""Experimental calibrated pixel measurements and template matching, not a learned classifier."""
import argparse
import json
import shutil
from pathlib import Path
from build_dataset import ROOT,require,integer,read
from annotator_core import clean_entry,atomic_write
from video_ocr import run,crop_filter

def bar_percent(raw,width,height,filled,empty,tolerance=40):
    """Classify a left-to-right solid bar, abstain on ambiguous/mixed columns."""
    require(len(raw)==width*height*3 and width>=8 and height>=2,"invalid RGB crop")
    require(filled and empty and all(len(c)==3 and all(integer(v) and 0<=v<=255 for v in c) for c in filled+empty),"invalid palette")
    require(integer(tolerance) and 0<tolerance<=255,"invalid tolerance")
    def dist(p,c):return sum((a-b)**2 for a,b in zip(p,c))
    limit=tolerance*tolerance
    flags=[]
    for x in range(width):
        votes=[0,0]
        for y in range(height):
            i=(y*width+x)*3;p=raw[i:i+3]
            a=min(dist(p,c) for c in filled);b=min(dist(p,c) for c in empty)
            if a<=limit and a<b:votes[0]+=1
            elif b<=limit and b<a:votes[1]+=1
        flags.append(1 if votes[0]>=.75*height else 0 if votes[1]>=.75*height else None)
    # Fit a single fill boundary; reject substantial mismatches or unclear columns.
    errors=[sum(v is None or v!=int(x<end) for x,v in enumerate(flags)) for end in range(width+1)]
    best=min(errors);winners=[i for i,e in enumerate(errors) if e==best]
    if best>width*.10 or len(winners)>max(2,width*.05):return None
    return {"hp_percent_estimate":round(100*sum(winners)/len(winners)/width),
            "fit_fraction":1-best/width,"review_required":True}

def template_match(raw,templates,max_distance=.12,min_margin=.03):
    """Mean absolute RGB distance on calibrated aligned 32x32 crops, with rejection."""
    require(0<max_distance<1 and 0<min_margin<1 and len(raw)>0,"invalid matching threshold")
    require(len(templates)>=2 and all(len(v)==len(raw) for v in templates.values()),"at least two same-size templates")
    ranks=sorted((sum(abs(a-b) for a,b in zip(raw,v))/(255*len(raw)),k) for k,v in templates.items())
    distance,name=ranks[0];margin=ranks[1][0]-distance
    if distance>max_distance or margin<min_margin:return None
    return {"species_candidate":name,"distance":distance,"margin":margin,"review_required":True}

def rgb_crop(video,ms,region,width,height):
    # Reuse normalized region validator, replace grayscale/scale tail.
    crop=crop_filter(region).split(",")[0]
    raw=run(["ffmpeg","-nostdin","-loglevel","error","-ss",f"{ms/1000:.3f}","-i",str(video),
             "-frames:v","1","-vf",f"{crop},scale={width}:{height}","-pix_fmt","rgb24","-f","rawvideo","pipe:1"]).stdout
    require(len(raw)==width*height*3,"no full RGB frame")
    return raw

def scan(video,entry,offset,profile,times,profile_dir):
    require(profile.get("example_only") is not True,"calibrate the example profile before use")
    require(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg/ffprobe required")
    require(video.is_file() and integer(offset) and offset>=0,"local video and offset required")
    start=entry["start_ms"]-offset;duration=entry["end_ms"]-entry["start_ms"]
    require(start>=0 and 0<duration<=3600000,"invalid segment")
    probe=json.loads(run(["ffprobe","-v","error","-show_entries","format=duration","-of","json",str(video)]).stdout)
    require(start+duration<=float(probe["format"]["duration"])*1000+1,"segment exceeds video")
    require(profile.get("schema_version")==1 and 1<=len(profile["slots"])<=4,"profile schema/slots")
    require(1<=len(times)<=300 and len(set(times))==len(times) and all(integer(t) and 0<=t<duration for t in times),"invalid timestamps")
    require(len({s["id"] for s in profile["slots"]})==len(profile["slots"]),"duplicate slot")
    prepared=[]
    for s in profile["slots"]:
        bar=s.get("bar");sprite=s.get("sprite");refs={}
        require(bar or sprite,"empty slot profile")
        if sprite:
            for name,relative in sprite["templates"].items():
                path=(profile_dir/relative).resolve()
                require(path.is_relative_to(profile_dir.resolve()) and path.is_file(),"local template missing")
                # Raw RGB reference, exactly 32x32x3 bytes.
                require(path.stat().st_size==3072,"template must be 32x32 RGB24")
                refs[name]=path.read_bytes()
        prepared.append((s,bar,sprite,refs))
    result=[]
    for ts in sorted(times):
        for s,bar,sprite,refs in prepared:
            item={"timestamp_ms":ts,"slot":s["id"],"review_required":True}
            if bar:item["bar"]=bar_percent(rgb_crop(video,start+ts,bar["region"],64,12),64,12,bar["filled"],bar["empty"],bar.get("tolerance",40))
            if sprite:item["sprite"]=template_match(rgb_crop(video,start+ts,sprite["region"],32,32),refs,sprite.get("max_distance",.12),sprite.get("min_margin",.03))
            result.append(item)
    return {"schema_version":1,"kind":"visual_candidates","source_id":entry["source_id"],"segment_start_ms":entry["start_ms"],
            "observations":result,"note":"Calibrated visual estimates only; no automatic event or training label."}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("catalog","entry","video","profile","output"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--offset-ms",type=int,default=0);p.add_argument("--times-ms",nargs="+",type=int,required=True)
    a=p.parse_args()
    require(a.output.resolve().is_relative_to((ROOT/"annotations/local").resolve()) and not a.output.exists(),"new local output required")
    entry=read(a.entry);clean_entry(read(a.catalog),entry)
    atomic_write(a.output,scan(a.video.resolve(),entry,a.offset_ms,read(a.profile),a.times_ms,a.profile.resolve().parent))
if __name__=="__main__":main()
