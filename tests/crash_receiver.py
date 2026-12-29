import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


@dataclass
class ReceiverState:
    received: threading.Event = field(default_factory=threading.Event)
    release: threading.Event = field(default_factory=threading.Event)
    bodies: list[bytes] = field(default_factory=list)
    event_ids: list[str] = field(default_factory=list)


class CrashTestServer(ThreadingHTTPServer):
    daemon_threads = True
    state: ReceiverState


class CrashTestReceiver(BaseHTTPRequestHandler):
    server: CrashTestServer

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers.get("content-length", "0")))
        self.server.state.bodies.append(body)
        self.server.state.event_ids.append(self.headers.get("x-event-id", ""))
        self.server.state.received.set()
        self.server.state.release.wait(timeout=15)
        try:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"accepted")
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, format: str, *args: object) -> None:
        pass
