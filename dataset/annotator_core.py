"""Local annotation workspace. No remote media access or inferred decisions."""
from pathlib import Path
import json
import hashlib
import os
import tempfile
from build_dataset import ROOT, require, integer, identifier, read, convert_report, lookup, TYPES
from prepare_training import prepare, sheets, action, state_slots
from validate_catalog import validate

def atomic_write(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".annotation-",dir=path.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as file:
            json.dump(data,file,ensure_ascii=False,indent=2,allow_nan=False)
            file.write("\n")
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def clean_entry(catalog, entry):
    t,s=lookup(catalog,entry["tournament_id"],entry["source_id"])
    require(entry.get("division")=="masters","Masters only")
    require(identifier(entry["series_id"]) and integer(entry["game_number"]) and entry["game_number"]>0,"invalid series/game")
    p=entry["players"]
    require(set(p)=={"A","B"} and all(identifier(v) for v in p.values()) and p["A"]!=p["B"],"invalid players")
    start,end=entry["start_ms"],entry["end_ms"]
    require(integer(start) and integer(end) and 0<=start<end,"invalid segment")
    require(s.get("media_download_permission")=="authorized" and s.get("media_download_permission_evidence"),
            "documented local media permission required for this video workspace")
    mapping=entry.get("report_side_mapping")
    require(mapping is None or mapping in ({"own":"A","opponent":"B"},{"own":"B","opponent":"A"}) and bool(entry.get("side_mapping_evidence","").strip()),"invalid mapping")
    return f"{t['id']}:{entry['series_id']}:{entry['game_number']}"

class Workspace:
    def __init__(self, path, catalog):
        self.path=path.resolve()
        require(self.path.is_relative_to((ROOT/"annotations/local").resolve()),"workspace must be under dataset/annotations/local")
        require(not validate(catalog),"invalid catalog")
        self.catalog=catalog
        self.path.mkdir(parents=True,exist_ok=True)
    def load(self,name,default):
        p=self.path/name
        return read(p) if p.is_file() else default
    def manifest(self):
        return self.load("manifest.json",{"schema_version":1,"games":[]})
    def decisions(self):
        return self.load("decisions.json",{"schema_version":1,"decisions":[]})
    def team_sheets(self):
        return self.load("sheets.json",{"schema_version":1,"sheets":[]})
    def save_sheets(self,data):
        sheets(self.catalog,data)
        if self.decisions()["decisions"]:
            prepare(self.catalog,self.built_games(),data,self.decisions())
        atomic_write(self.path/"sheets.json",data)
    def save_game(self,entry,report):
        gid=clean_entry(self.catalog,entry)
        convert_report(report,entry["end_ms"]-entry["start_ms"])
        manifest=self.manifest()
        entries=manifest["games"]
        old=next((x for x in entries if self.game_id(x)==gid),None)
        for x in entries:
            if self.game_id(x)==gid: continue
            if x["tournament_id"]==entry["tournament_id"] and x["series_id"]==entry["series_id"]:
                require(set(x["players"].values())==set(entry["players"].values()),"series player mismatch")
            if x["source_id"]==entry["source_id"]:
                require(entry["end_ms"]<=x["start_ms"] or entry["start_ms"]>=x["end_ms"],"overlapping VOD segments")
        # A report revision changes event IDs: explicitly delete dependent decisions first.
        if old is not None and any(x["game_id"]==gid for x in self.decisions()["decisions"]):
            require(old==entry or old==dict(entry,report=old["report"]),"remove decisions before changing metadata")
            require(self.load(old["report"],None)==report,"remove decisions before changing events")
        # Content-addressed reports make a crash between writes harmless: old manifest remains valid.
        digest=hashlib.sha256(json.dumps(report,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()).hexdigest()
        filename="reports/"+gid.replace(":","__")+"-"+digest[:20]+".json"
        item=dict(entry,report=filename)
        atomic_write(self.path/filename,report)
        manifest["games"]=[x for x in entries if self.game_id(x)!=gid]+[item]
        atomic_write(self.path/"manifest.json",manifest)
        return gid
    @staticmethod
    def game_id(e):
        return f"{e['tournament_id']}:{e['series_id']}:{e['game_number']}"
    def reopen(self,game_id):
        entry=next((x for x in self.manifest()["games"] if self.game_id(x)==game_id),None)
        require(entry is not None,"unknown game")
        clean_entry(self.catalog,entry)
        path=(self.path/entry["report"]).resolve()
        require(path.is_relative_to(self.path),"invalid report path")
        return {"entry":entry,"report":read(path)}
    def built_games(self):
        from build_dataset import build
        return build(self.catalog,self.manifest(),self.path)
    def save_decision(self,decision):
        data=self.decisions()
        key=lambda d:(d["game_id"],d["side"],d["turn"])
        data["decisions"]=[x for x in data["decisions"] if key(x)!=key(decision)]+[decision]
        rows=prepare(self.catalog,self.built_games(),self.team_sheets(),data)
        atomic_write(self.path/"decisions.json",data)
        return len(rows)
    def delete_decision(self,game_id,side,turn):
        data=self.decisions()
        data["decisions"]=[d for d in data["decisions"] if (d["game_id"],d["side"],d["turn"])!=(game_id,side,turn)]
        atomic_write(self.path/"decisions.json",data)
    def status(self):
        gs=self.manifest()["games"]
        return {"games":len(gs),"events":sum(len(self.load(g["report"],{"events":[]})["events"]) for g in gs),
                "sheets":len(self.team_sheets()["sheets"]),"decisions":len(self.decisions()["decisions"])}
