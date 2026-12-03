"""Explicit one-shot LAN transfer. HTTP is not encrypted; use only a trusted private network."""
import argparse,hmac,ipaddress,json,secrets,tempfile,os
from contextlib import closing
from http.server import HTTPServer,BaseHTTPRequestHandler
from pathlib import Path
from archive import LOCAL,connect,ingest,require,MAX_VIDEO
PAGE=b"""<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1"><h1>VGC local transfer</h1><p>Trusted Wi-Fi only: HTTP is unencrypted. Select an exported ZIP and enter the token shown on PC.</p><label>Token <input id="token" autocomplete="off"></label><p><label>ZIP <input id="file" type="file" accept=".zip"></label></p><button id="send">Import to PC</button><pre id="result"></pre><script>document.getElementById('send').onclick=async()=>{const f=document.getElementById('file').files[0],r=document.getElementById('result');if(!f)return;r.textContent='Uploading...';try{const x=await fetch('/upload',{method:'POST',headers:{'X-VGC-Token':document.getElementById('token').value},body:f});r.textContent=await x.text()}catch(e){r.textContent=String(e)}};</script>"""
def handler(token,dbpath,server_state):
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup();self.connection.settimeout(30)
        def reply(self,status,body,kind="application/json"):
            self.send_response(status);self.send_header("Content-Type",kind);self.send_header("Cache-Control","no-store")
            self.send_header("Content-Length",str(len(body)));self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Security-Policy","default-src 'none'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
            self.end_headers();self.wfile.write(body)
        def do_GET(self):
            if self.path!="/":self.reply(404,b"{}");return
            self.reply(200,PAGE,"text/html; charset=utf-8")
        def do_POST(self):
            if self.path!="/upload" or server_state["done"] or not hmac.compare_digest(self.headers.get("X-VGC-Token",""),token):
                self.reply(403,b'{"error":"unauthorized"}');return
            name=None
            try:
                size=int(self.headers.get("Content-Length","0"))
                require(0<size<=MAX_VIDEO+32_000_000,"invalid upload size")
                require(not self.headers.get("Transfer-Encoding"),"chunked transfer unsupported")
                LOCAL.mkdir(parents=True,exist_ok=True)
                with tempfile.NamedTemporaryFile(dir=LOCAL,suffix=".zip",delete=False) as out:
                    name=out.name;remaining=size
                    while remaining:
                        chunk=self.rfile.read(min(remaining,1024*1024));require(chunk,"incomplete upload")
                        out.write(chunk);remaining-=len(chunk)
                with closing(connect(dbpath)) as db:result=ingest(db,Path(name))
                server_state["done"]=True
                self.reply(200,json.dumps(result).encode())
            except Exception:
                self.reply(400,b'{"error":"upload or archive verification failed"}')
            finally:
                if name:Path(name).unlink(missing_ok=True)
    return Handler
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--bind",required=True);p.add_argument("--port",type=int,default=8766)
    p.add_argument("--trusted-lan",action="store_true");a=p.parse_args()
    ip=ipaddress.ip_address(a.bind)
    require(a.trusted_lan and ip.version==4 and (ip.is_loopback or any(ip in ipaddress.ip_network(n) for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16"))),"explicit private IPv4 and trusted LAN required")
    token=secrets.token_urlsafe(24);state={"done":False}
    with HTTPServer((a.bind,a.port),handler(token,LOCAL/"vgc.sqlite3",state)) as server:
        print(f"http://{a.bind}:{a.port}/  token: {token}",flush=True)
        print("One successful upload then exit. Ctrl+C cancels. HTTP is unencrypted.",flush=True)
        while not state["done"]:server.handle_request()
if __name__=="__main__":main()
