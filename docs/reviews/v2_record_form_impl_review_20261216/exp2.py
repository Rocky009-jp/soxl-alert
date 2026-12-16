"""A 200 whose body stalls: what does post() say? (127.0.0.1 only; proxies left out.)"""
import sys, threading, time, http.server
sys.path.insert(0, sys.argv[1])
from v2_record import form as F
seen = []
class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        seen.append(self.rfile.read(n))
        self.send_response(200)
        self.send_header("Content-Length", "5000")
        self.end_headers()
        self.wfile.write(b"x" * 10); self.wfile.flush()
        if self.path == "/stall":
            time.sleep(3)
        # then close without the rest
    def log_message(self, *a): pass
srv = http.server.HTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = "http://127.0.0.1:%d" % srv.server_address[1]
op = F.make_opener({})
print("stalled body after 200 ->", F.post(op.open, base + "/stall", b"entry.1=x", timeout=1), "| server received the row:", len(seen))
print("short body after 200   ->", F.post(op.open, base + "/short", b"entry.1=x", timeout=1), "| server received the row:", len(seen))
srv.shutdown()
