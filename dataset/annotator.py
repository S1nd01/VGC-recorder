"""Serve the local annotation UI on loopback only. Python 3.10+."""
import argparse
import json
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
import webbrowser
from build_dataset import ROOT, read, require
from annotator_core import Workspace

def handler_for(workspace,secret):
    class Handler(BaseHTTPRequestHandler):
        def allowed_host(self):
            return self.headers.get("Host")==f"127.0.0.1:{self.server.server_port}"
        def send_json(self,status,payload):
            body=json.dumps(payload,ensure_ascii=False).encode()
            self.send_response(status);self.send_header("Content-Type","application/json; charset=utf-8")
            self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        def do_GET(self):
            if not self.allowed_host(): return self.send_json(403,{"error":"local host required"})
            path=urlparse(self.path).path
            if path=="/":
                body=(ROOT/"annotator"/"index.html").read_text(encoding="utf-8").replace("__LOCAL_TOKEN__",secret).encode()
                self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8")
                self.send_header("Content-Security-Policy","default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; media-src blob:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'")
                self.send_header("Cache-Control","no-store");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
            elif path=="/api/state" and self.headers.get("X-Local-Token")==secret:
                self.send_json(200,{"catalog":workspace.catalog,"manifest":workspace.manifest(),"sheets":workspace.team_sheets(),"decisions":workspace.decisions(),"status":workspace.status()})
            else:self.send_json(404,{"error":"not found"})
        def do_POST(self):
            if not self.allowed_host() or self.headers.get("Origin")!=f"http://127.0.0.1:{self.server.server_port}" or self.headers.get("X-Local-Token")!=secret:
                return self.send_json(403,{"error":"local token required"})
            try:
                n=int(self.headers.get("Content-Length","0"));require(0<n<=8_000_000,"request too large")
                require(self.headers.get("Content-Type")=="application/json","JSON required")
                data=json.loads(self.rfile.read(n))
                path=urlparse(self.path).path
                with self.server.write_lock:
                    if path=="/api/reopen": result=workspace.reopen(data["game_id"])
                    elif path=="/api/game": result=workspace.save_game(data["entry"],data["report"])
                    elif path=="/api/sheets": result=workspace.save_sheets(data)
                    elif path=="/api/decision": result=workspace.save_decision(data)
                    elif path=="/api/delete-decision": result=workspace.delete_decision(data["game_id"],data["side"],data["turn"])
                    else:return self.send_json(404,{"error":"not found"})
                self.send_json(200,{"result":result,"status":workspace.status()})
            except (ValueError,TypeError,KeyError,OSError) as exc:self.send_json(400,{"error":str(exc)})
    return Handler
def main():
    import threading
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--catalog",type=Path,required=True)
    p.add_argument("--workspace",type=Path,default=ROOT/"annotations/local")
    p.add_argument("--port",type=int,default=8765)
    p.add_argument("--no-browser",action="store_true")
    args=p.parse_args()
    ws=Workspace(args.workspace,read(args.catalog))
    server=ThreadingHTTPServer(("127.0.0.1",args.port),handler_for(ws,secrets.token_hex(32)))
    server.write_lock=threading.Lock()
    url=f"http://127.0.0.1:{server.server_port}/"
    print(url,flush=True)
    if not args.no_browser:webbrowser.open(url)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
if __name__=="__main__":main()
