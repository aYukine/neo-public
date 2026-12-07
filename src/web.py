import json
import queue
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PAGE = Path(__file__).parent / "index.html"


class Web:
    def __init__(self, host, port, on_say, on_set):
        self.on_say, self.on_set = on_say, on_set       # what to do when you type / click a switch
        self.state = {}                                 # mic, voice, short, speaking, thinking, hearing...
        self.clients = []                               # one queue per open browser tab
        self.lock = threading.Lock()
        self.server = ThreadingHTTPServer((host, port), self.make_handler())
        self.server.daemon_threads = True
        self.url = f"http://localhost:{port}"

    def start(self):
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def send(self, event):
        """Push an event to every open tab."""
        with self.lock:
            if event["type"] == "state":
                self.state.update({k: v for k, v in event.items() if k != "type"})
            for client in self.clients:
                client.put(event)

    def set(self, **changes):                           # web.set(speaking=True)
        self.send({"type": "state", **changes})

    def make_handler(self):
        web = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):               # keep the terminal quiet
                pass

            def reply(self, code, body, kind="application/json"):
                self.send_response(code)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path == "/":
                    self.reply(200, PAGE.read_bytes(), "text/html; charset=utf-8")
                elif self.path == "/events":
                    self.events()
                else:
                    self.reply(404, b"{}")

            def do_POST(self):
                data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                if self.path == "/say" and data.get("text", "").strip():
                    web.on_say(data["text"].strip())
                elif self.path == "/set" and "name" in data:
                    web.on_set(data["name"], data.get("value"))
                self.reply(200, b'{"ok": true}')

            def events(self):
                inbox = queue.Queue()
                with web.lock:
                    web.clients.append(inbox)
                    first = {"type": "snapshot", "state": web.state}
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                try:
                    self.wfile.write(f"data: {json.dumps(first)}\n\n".encode())
                    while True:
                        try:
                            event = inbox.get(timeout=15)
                            self.wfile.write(f"data: {json.dumps(event)}\n\n".encode())
                        except queue.Empty:
                            self.wfile.write(b": ping\n\n")        # "still here"
                        self.wfile.flush()
                except OSError:                                    # the tab was closed
                    pass
                finally:
                    with web.lock:
                        web.clients.remove(inbox)

        return Handler