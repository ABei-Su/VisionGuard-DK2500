"""Standard-library RC12 web dashboard server."""

from __future__ import annotations

import json
import mimetypes
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict
from urllib.parse import urlparse

try:
    import cv2  # type: ignore
except Exception:  # pragma: no cover
    cv2 = None  # type: ignore

from visionguard.web.rc12_perf import RC12WebPerf
from visionguard.web.rc12_state import enrich_state, readiness_snapshot, voice_snapshot

ROOT = Path(__file__).resolve().parents[3]
STATIC_ROOT = ROOT / "web_static" / "rc12"


class RC12StateProvider:
    def __init__(self, initial_state: Dict[str, Any] | None = None) -> None:
        self.lock = threading.Lock()
        self.state = enrich_state(initial_state or {})
        self.frames: Dict[str, bytes] = {}
        self.perf = RC12WebPerf()

    def update(self, state: Dict[str, Any], frames: Dict[str, Any] | None = None) -> None:
        jpg: Dict[str, bytes] = {}
        if frames and cv2 is not None:
            for name, frame in frames.items():
                try:
                    params = [int(cv2.IMWRITE_JPEG_QUALITY), 80] if hasattr(cv2, "IMWRITE_JPEG_QUALITY") else []
                    ok, enc = cv2.imencode(".jpg", frame, params)
                    if ok:
                        jpg[name] = enc.tobytes()
                except Exception:
                    pass
        with self.lock:
            self.state = enrich_state(state)
            if jpg:
                self.frames = jpg

    def get_state(self) -> Dict[str, Any]:
        with self.lock:
            return dict(self.state)

    def get_frame(self, name: str) -> bytes | None:
        with self.lock:
            self.perf.frame_requests += 1
            return self.frames.get(name)

    def get_performance(self) -> Dict[str, Any]:
        with self.lock:
            return self.perf.to_dict()


def make_handler(provider: RC12StateProvider) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def do_HEAD(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path == "/":
                self._head(200, "text/html; charset=utf-8")
                return
            if path.startswith("/static/"):
                target = STATIC_ROOT / path.removeprefix("/static/")
                if target.exists() and target.is_file():
                    self._head(200, mimetypes.guess_type(str(target))[0] or "application/octet-stream")
                    return
            if path.startswith("/api/"):
                self._head(200, "application/json; charset=utf-8")
                return
            self._head(404, "text/plain")

        def do_GET(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            state = provider.get_state()
            if path == "/":
                self._file(STATIC_ROOT / "index.html", "text/html; charset=utf-8")
                return
            if path.startswith("/static/"):
                self._file(STATIC_ROOT / path.removeprefix("/static/"))
                return
            if path == "/api/state":
                self._json(state)
                return
            if path == "/api/health":
                self._json({"health": state.get("health", {}), "cameras": state.get("cameras", {}), "voice": state.get("voice", {}), "readiness": state.get("readiness", {}), "helmet_mount_calibration": state.get("helmet_mount_calibration", {})})
                return
            if path == "/api/readiness":
                self._json(state.get("readiness") or readiness_snapshot())
                return
            if path == "/api/voice":
                self._json(state.get("voice") or voice_snapshot())
                return
            if path == "/api/truthfulness":
                self._json(state.get("truthfulness", {}))
                return
            if path == "/api/performance":
                self._json(provider.get_performance())
                return
            if path == "/api/sensors":
                self._json({k: state.get(k, {}) for k in ("cameras", "lidar", "h30", "g60", "voice")})
                return
            if path == "/api/yolo":
                self._json(state.get("yolo", {}))
                return
            if path == "/api/risk":
                self._json({"base_risk": state.get("base_risk", {}), "final_risk": state.get("final_risk", {}), "risk_sources": state.get("risk_sources", [])})
                return
            if path.startswith("/api/frame/"):
                name = path.rsplit("/", 1)[-1]
                aliases = {"front": "front_main", "rear_left": "rear_left", "rear_right": "rear_right"}
                raw = provider.get_frame(aliases.get(name, name))
                if raw is None:
                    self.send_response(404)
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(raw)
                return
            self.send_response(404)
            self.end_headers()

        def _head(self, code: int, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()

        def _json(self, data: Any) -> None:
            raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _file(self, path: Path, ctype: str | None = None) -> None:
            if not path.exists() or not path.is_file():
                self.send_response(404)
                self.end_headers()
                return
            raw = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype or mimetypes.guess_type(str(path))[0] or "application/octet-stream")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    return Handler


def run_server(host: str, port: int, provider: RC12StateProvider, stop_event: threading.Event | None = None) -> None:
    server = ThreadingHTTPServer((host, int(port)), make_handler(provider))
    server.timeout = 0.5
    print(f"RC12_WEB_SERVER_STARTED host={host} port={port} url=http://{host}:{port}", flush=True)
    try:
        while stop_event is None or not stop_event.is_set():
            server.handle_request()
    finally:
        server.server_close()
        print("RC12_WEB_SERVER_STOPPED", flush=True)
