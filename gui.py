"""The graphical version: a page served only to this computer. Start it with ./run.sh --gui"""
import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import check
import hidden

HERE = Path(__file__).resolve().parent
MAX_BYTES = 5_000_000
BUSY = threading.Lock()         # one check at a time; they already use the whole machine


def analyze(text, config, send):
    send({"hidden": hidden.scan(text)})
    import keyed
    import torch
    torch.set_num_threads(1)    # this setting is per thread, and keyed.py only set it for its own
    names = [m["name"] for m in config["models"]]
    results, problems = keyed.run(text, config, lambda n: send({"checking": n, "step": names.index(n), "of": len(names)}))
    hits = check.hits(results)
    for r in results:
        r["found"] = r in hits
    send({"results": sorted(results, key=lambda r: r["p"]), "problems": problems, "bar": check.FOUND,
          "short": max((r["tokens"] for r in results), default=0) < check.SHORT})


def explain(body, config):
    import keyed
    import torch
    torch.set_num_threads(1)
    model = next(m for m in config["models"] if m["name"] == body["model"])
    mark = next(m for m in config["watermarks"] if m["name"] == body["mark"])
    if body["device"] not in keyed.devices(mark["scheme"]):
        raise ValueError("unknown device")
    return keyed.explain(body["text"], model["repo"], mark, body["device"])


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, data, kind="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; "
                         "script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def local(self):
        """Other websites can reach this port through the browser. Their requests carry another Host or Origin."""
        here = f"127.0.0.1:{self.server.server_port}"
        if self.headers.get("Host") == here and self.headers.get("Origin", "http://" + here) == "http://" + here:
            return True
        self.reply(403, b"{}")
        return False

    def do_GET(self):
        if not self.local():
            return
        samples = {f"/samples/{p.name}": p for p in (HERE / "samples").glob("*.txt")}
        if self.path == "/":
            self.reply(200, (HERE / "gui.html").read_bytes(), "text/html")
        elif self.path == "/text":
            self.reply(200, self.server.text.encode(), "text/plain")
        elif self.path in samples:
            self.reply(200, samples[self.path].read_bytes(), "text/plain")
        else:
            self.reply(404, b"{}")

    def do_POST(self):
        if not self.local():
            return
        try:
            size = int(self.headers.get("Content-Length", 0))
            if size > MAX_BYTES:
                return self.reply(413, b'{"error": "That text is too long."}')
            body = json.loads(self.rfile.read(size))
            body["text"] = body["text"].encode("utf-8", "replace").decode()     # half an emoji can't be encoded
        except (ValueError, KeyError, TypeError, AttributeError):
            return self.reply(400, b'{"error": "Bad request."}')
        if self.path == "/explain":
            try:
                with BUSY:
                    self.reply(200, json.dumps(explain(body, self.server.config)).encode())
            except (KeyError, StopIteration, ValueError):
                self.reply(400, b'{"error": "Unknown check."}')
        elif self.path == "/check":
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.end_headers()

            def send(message):
                self.wfile.write(json.dumps(message).encode() + b"\n")

            try:
                with BUSY:
                    analyze(body["text"], self.server.config, send)
            except (BrokenPipeError, ConnectionResetError):
                pass                                    # the page was closed or started over
            except Exception as e:
                send({"error": f"{type(e).__name__}: {e}"})
                raise
        else:
            self.reply(404, b"{}")

    def log_message(self, *args):
        pass


def make_server(text, config, port=0):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    server.text, server.config = text, config
    return server


def serve(text, config, browser=True):
    server = make_server(text, config)
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"Open {url} in a browser on this computer. Press Ctrl+C here to quit.", flush=True)
    if browser:
        threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
