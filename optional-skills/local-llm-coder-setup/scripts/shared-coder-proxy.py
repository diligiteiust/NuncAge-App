#!/usr/bin/env python3
"""Shared local coder: always-on, tiny OpenAI-compatible front door on 0.0.0.0:1235.

* Starts llama-server (start-coding-server.sh, backend on 127.0.0.1:1236) on the first real request.
* Refuses to start while the GPU is busy (gpu.lock held by another GPU job such as music renders or image or 3D generators,
  LM Studio generating): waits up to WAIT_S seconds, then answers 503 with the reason and Retry-After.
* Stops the backend (and releases ~/local-dev-agent/gpu.lock) after IDLE_MIN minutes with no requests.
* Never touches LM Studio (port 1234).
Env: HOST=0.0.0.0 PORT=1235 BACKEND_PORT=1236 IDLE_MIN=15 WAIT_S=300 PRESET=<from shared-coder.preset or DEFAULT_PRESET>
"""
import http.client, http.server, json, os, socketserver, subprocess, threading, time

AGENT = os.path.expanduser("~/local-dev-agent")
HOST = os.environ.get("HOST", "0.0.0.0"); PORT = int(os.environ.get("PORT", "1235"))
BPORT = int(os.environ.get("BACKEND_PORT", "1236")); IDLE = float(os.environ.get("IDLE_MIN", "15")) * 60
WAIT_S = os.environ.get("WAIT_S", "300")
LOG = os.path.join(AGENT, "logs", "shared-coder-proxy.log")
lock = threading.Lock(); state = {"last": time.time(), "inflight": 0}

def log(msg):
    with open(LOG, "a") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")

def preset():
    p = os.environ.get("PRESET")
    f = os.path.join(AGENT, "shared-coder.preset")
    if not p and os.path.exists(f): p = open(f).read().strip()
    return p or ""

def alias_of(p):
    cmd = '. "' + AGENT + '/coder-models.conf"; preset "$' + '{1:-$DEFAULT_PRESET}" && echo "$ALIAS"'
    out = subprocess.run(["bash", "-c", cmd, "_", p], capture_output=True, text=True)
    return out.stdout.strip() or "local-coder"

def backend_up():
    try:
        c = http.client.HTTPConnection("127.0.0.1", BPORT, timeout=2); c.request("GET", "/health"); r = c.getresponse(); r.read(); return r.status == 200
    except OSError: return False

def ensure_backend():
    """Return None when the backend is up, else an error string (GPU busy / start failure)."""
    with lock:
        if backend_up(): return None
        env = dict(os.environ, PORT=str(BPORT), HOST="127.0.0.1", WAIT_S=WAIT_S)
        p = preset(); args = [os.path.join(AGENT, "start-coding-server.sh")] + ([p] if p else [])
        log(f"starting backend preset={p or 'default'}")
        r = subprocess.run(args, env=env, capture_output=True, text=True)
        if r.returncode != 0 or not backend_up():
            msg = (r.stderr or r.stdout).strip().splitlines()[-1:] or ["start failed"]
            log("start refused/failed: " + msg[0]); return msg[0]
        state["last"] = time.time(); log("backend up"); return None

def idle_reaper():
    while True:
        time.sleep(30)
        if state["inflight"] == 0 and time.time() - state["last"] > IDLE and backend_up():
            with lock:
                if state["inflight"] == 0 and time.time() - state["last"] > IDLE:
                    log(f"idle {int((time.time()-state['last'])/60)} min: stopping backend")
                    subprocess.run([os.path.join(AGENT, "stop-coding-server.sh")], capture_output=True)

class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def _json(self, code, obj, extra=None):
        b = json.dumps(obj).encode(); self.send_response(code)
        self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        for k, v in (extra or {}).items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path in ("/health", "/v1/health"):
            return self._json(200, {"status": "ok", "backend": "up" if backend_up() else "down (starts on first request)", "model": alias_of(preset())})
        if self.path.rstrip("/") == "/v1/models" and not backend_up():
            return self._json(200, {"object": "list", "data": [{"id": alias_of(preset()), "object": "model", "owned_by": "shared-coder"}]})
        self._proxy()
    def do_POST(self): self._proxy()
    def _proxy(self):
        n = int(self.headers.get("Content-Length") or 0); body = self.rfile.read(n) if n else None
        state["inflight"] += 1; state["last"] = time.time()
        try:
            err = ensure_backend()
            if err: return self._json(503, {"error": {"message": f"local coder unavailable: {err}", "type": "gpu_busy"}}, {"Retry-After": "120"})
            c = http.client.HTTPConnection("127.0.0.1", BPORT, timeout=3600)
            hdrs = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "content-length", "connection", "accept-encoding")}
            if body is not None: hdrs["Content-Length"] = str(len(body))
            c.request(self.command, self.path, body=body, headers=hdrs); r = c.getresponse()
            self.send_response(r.status)
            for k, v in r.getheaders():
                if k.lower() not in ("transfer-encoding", "connection", "content-length"): self.send_header(k, v)
            self.send_header("Transfer-Encoding", "chunked"); self.end_headers()
            while True:
                chunk = r.read1(65536)
                if not chunk: break
                self.wfile.write(b"%x\r\n%s\r\n" % (len(chunk), chunk)); self.wfile.flush()
                state["last"] = time.time()
            self.wfile.write(b"0\r\n\r\n"); self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError): pass
        finally:
            state["inflight"] -= 1; state["last"] = time.time()

class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True; allow_reuse_address = True

if __name__ == "__main__":
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    threading.Thread(target=idle_reaper, daemon=True).start()
    log(f"proxy listening on {HOST}:{PORT} -> 127.0.0.1:{BPORT}, idle {IDLE/60:.0f} min")
    S((HOST, PORT), H).serve_forever()
