"""Standard-library RC10 web dashboard server."""

from __future__ import annotations

import json
import mimetypes
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Dict
from urllib.parse import urlparse

try:
    import cv2  # type: ignore
except Exception:  # pragma: no cover
    cv2 = None  # type: ignore

from .rc10_static import STATIC_ROOT, static_path


class RC10StateProvider:
    def __init__(self, initial_state: Dict[str, Any] | None = None) -> None:
        self.lock = threading.Lock()
        self.state = initial_state or {}
        self.frames: Dict[str, bytes] = {}

    def update(self, state: Dict[str, Any], frames: Dict[str, Any] | None = None) -> None:
        jpeg_frames: Dict[str, bytes] = {}
        if frames and cv2 is not None:
            for name, frame in frames.items():
                try:
                    ok, encoded = cv2.imencode(".jpg", frame)
                    if ok:
                        jpeg_frames[name] = encoded.tobytes()
                except Exception:
                    pass
        with self.lock:
            self.state = state
            if jpeg_frames:
                self.frames = jpeg_frames

    def get_state(self) -> Dict[str, Any]:
        with self.lock:
            return dict(self.state)

    def get_frame(self, name: str) -> bytes | None:
        with self.lock:
            return self.frames.get(name)


def make_handler(provider: RC10StateProvider) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003
            return

        def do_GET(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path == "/":
                self._send_file(static_path("index.html"), "text/html; charset=utf-8")
                return
            if path.startswith("/static/"):
                self._send_file(STATIC_ROOT / path.removeprefix("/static/"))
                return
            if path == "/api/state":
                self._send_json(provider.get_state())
                return
            if path == "/api/health":
                state = provider.get_state()
                self._send_json({"health": state.get("health", {}), "cameras": state.get("cameras", {}), "known_limits": state.get("known_limits", [])})
                return
            if path == "/api/sensors":
                state = provider.get_state()
                self._send_json({"cameras": state.get("cameras", {}), "lidar": state.get("lidar", {}), "h30": state.get("h30", {}), "g60": state.get("g60", {}), "voice": state.get("voice", {})})
                return
            if path == "/api/yolo":
                self._send_json(provider.get_state().get("yolo", {}))
                return
            if path == "/api/risk":
                state = provider.get_state()
                self._send_json({"base_risk": state.get("base_risk", {}), "final_risk": state.get("final_risk", {}), "risk_sources": state.get("risk_sources", [])})
                return
            if path == "/api/demo":
                self._send_json(provider.get_state().get("truthfulness", {}))
                return
            if path.startswith("/api/frame/"):
                name = path.rsplit("/", 1)[-1]
                aliases = {"front": "front_main", "rear_left": "rear_left", "rear_right": "rear_right"}
                data = provider.get_frame(aliases.get(name, name))
                if not data:
                    self.send_response(404)
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
                return
            self.send_response(404)
            self.end_headers()

        def _send_json(self, payload: Any) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _send_file(self, path: Path, content_type: str | None = None) -> None:
            if not path.exists() or not path.is_file():
                self.send_response(404)
                self.end_headers()
                return
            raw = path.read_bytes()
            ctype = content_type or mimetypes.guess_type(str(path))[0] or "application/octet-stream"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    return Handler


def run_server(host: str, port: int, provider: RC10StateProvider, stop_event: threading.Event | None = None) -> None:
    server = ThreadingHTTPServer((host, int(port)), make_handler(provider))
    server.timeout = 0.5
    print(f"RC10_WEB_SERVER_STARTED host={host} port={port} url=http://{host}:{port}")
    try:
        while stop_event is None or not stop_event.is_set():
            server.handle_request()
    finally:
        server.server_close()
        print("RC10_WEB_SERVER_STOPPED")

