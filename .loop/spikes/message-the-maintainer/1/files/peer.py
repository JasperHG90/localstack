import threading, urllib.request as u, time
from http.server import *
class H(BaseHTTPRequestHandler):
    def do_POST(s):
        s.rfile.read(int(s.headers['content-length'])); b=(s.path+" "+str(s.headers.get('authorization'))).encode()
        s.send_response(200);s.send_header('content-length',str(len(b)));s.end_headers();s.wfile.write(b)
    log_message=lambda *a:None
threading.Thread(target=HTTPServer(('127.0.0.1',8644),H).serve_forever,daemon=True).start()
time.sleep(3)
for who in ["operator","hermes","github-ci","agent","OPERATOR"]:
    r=u.Request("http://127.0.0.1:8090/a2a/cluster-maintainer",b"{}",{"x-who":who,"authorization":"Bearer callers-own"})
    try: print(who,"->",u.urlopen(r,timeout=5).read().decode())
    except Exception as e: print(who,"->",e, getattr(e,'read',lambda:b'')()[:200])
