"""Optional one-still Cycles endpoint for the private viewer on the same Tailscale host."""

import argparse
import json
import math
import re
import subprocess
import tempfile
import threading
import tomllib
from dataclasses import dataclass
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from scripts.render_view import LAYERS, LEGS, load_case

ROOT = Path(__file__).resolve().parents[1]
TAILNET = IPv4Network("100.64.0.0/10")
MAX_BYTES = 1024
CASES = frozenset(
    p.stem
    for p in (ROOT / "reports/assets/cases").glob("*.js")
    if re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]*", p.stem)
)


@dataclass(frozen=True)
class Settings:
    origin: str
    port: int
    cuda: bool = False
    threads: int = 4
    samples: int = 16
    size: int = 1280

    def __post_init__(self):
        site = urlsplit(self.origin)
        if (
            not site.hostname
            or IPv4Address(site.hostname) not in TAILNET
            or not site.port
            or self.origin != f"http://{site.hostname}:{site.port}"
            or self.port == site.port
            or not 49152 <= self.port <= 65535
        ):
            raise ValueError("Use a literal Tailscale IPv4 origin and a separate high port")
        if (
            not 1 <= self.threads <= 32
            or not 1 <= self.samples <= 128
            or not 256 <= self.size <= 2048
        ):
            raise ValueError("Invalid render budget")

    @property
    def address(self):
        return urlsplit(self.origin).hostname


@lru_cache(maxsize=64)
def frame_count(case: str) -> int:
    return len(load_case(case)["frames"])


def request_view(data, size: int) -> tuple[str, int]:
    fields = {"case", "frame", "leg", "solo", "water", "hide", "camera", "aspect"}
    if not isinstance(data, dict) or data.keys() != fields:
        raise ValueError("Expected a camera and layer settings")
    if not isinstance(data["case"], str) or data["case"] not in CASES:
        raise ValueError("Unknown case")
    if not isinstance(data["leg"], str) or data["leg"] not in LEGS:
        raise ValueError("Unknown mooring")
    for key, maximum in [("frame", frame_count(data["case"]) - 1), ("water", 2), ("solo", 1)]:
        if type(data[key]) is not int or not 0 <= data[key] <= maximum:
            raise ValueError(f"Invalid {key}")
    hidden = data["hide"]
    if not isinstance(hidden, list) or not all(isinstance(x, str) and x in LAYERS for x in hidden):
        raise ValueError("Unknown part")
    cam = data["camera"]
    if (
        not isinstance(cam, list)
        or len(cam) != 6
        or not all(type(n) in (int, float) and abs(n) < 500 for n in cam)
        or math.dist(cam[:3], cam[3:]) <= 0.25
    ):
        raise ValueError("Invalid camera")
    aspect = data["aspect"]
    if type(aspect) not in (int, float) or not 0.1 <= aspect <= 10:
        raise ValueError("Invalid aspect ratio")
    params = dict(data, hide=",".join(sorted(set(hidden))), camera=",".join(map(str, cam)))
    return "?" + urlencode(sorted(params.items())), min(size, round(size * aspect))


@lru_cache(maxsize=6)
def render(settings: Settings, query: str, width: int) -> bytes:
    with tempfile.TemporaryDirectory(prefix="barrier-still-") as folder:
        output = Path(folder) / "view.png"
        command = [
            "blender",
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "-noaudio",
            "-t",
            str(settings.threads),
            "--python-exit-code",
            "1",
            "--python",
            "scripts/render_view.py",
            "--",
            query,
            "--output",
            str(output),
            "--width",
            str(width),
            "--samples",
            str(settings.samples),
        ]
        for device in [["--cuda"], []] if settings.cuda else [[]]:
            try:
                result = subprocess.run(
                    command + device, cwd=ROOT, stdin=subprocess.DEVNULL, timeout=150
                )
            except subprocess.TimeoutExpired:
                if not device:
                    raise
                continue
            if not result.returncode and output.is_file():
                return output.read_bytes()
        raise RuntimeError("Render failed")


class Server(ThreadingHTTPServer):
    def __init__(self, settings: Settings):
        self.settings = settings
        self.slot = threading.Lock()
        super().__init__(("0.0.0.0", settings.port), Handler)

    def verify_request(self, request, client_address):
        return (
            IPv4Address(client_address[0]) in TAILNET
            and request.getsockname()[0] == self.settings.address
        )


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    @property
    def renderer(self) -> Server:
        assert isinstance(self.server, Server)
        return self.server

    def permitted(self):
        cfg = self.renderer.settings
        if (
            self.path != "/render"
            or self.headers.get_all("Host") != [f"{cfg.address}:{cfg.port}"]
            or self.headers.get_all("Origin") != [cfg.origin]
        ):
            self.send_error(403)
            return False
        return True

    def reply(self, status: int, body: bytes = b""):
        self.send_response(status)
        self.send_header("Access-Control-Allow-Origin", self.renderer.settings.origin)
        self.send_header("Access-Control-Allow-Methods", "POST")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", "image/png" if status == 200 else "text/plain")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_OPTIONS(self):
        if self.permitted():
            self.reply(204)

    def do_POST(self):
        if not self.permitted():
            return
        length = self.headers.get("Content-Length", "")
        if (
            self.headers.get_content_type() != "application/json"
            or self.headers.get_all("Content-Length") != [length]
            or self.headers.get("Transfer-Encoding")
            or not re.fullmatch("[0-9]{1,4}", length)
            or not 0 < int(length) <= MAX_BYTES
        ):
            self.reply(400)
            return
        cfg = self.renderer.settings
        try:
            request = json.loads(self.rfile.read(int(length)))
            query, width = request_view(request, cfg.size)
        except (ValueError, RecursionError):
            self.reply(400)
            return
        if not self.renderer.slot.acquire(blocking=False):
            self.reply(429)
            return
        try:
            image = render(cfg, query, width)
        except (OSError, RuntimeError, subprocess.TimeoutExpired):
            self.reply(503)
            return
        finally:
            self.renderer.slot.release()
        self.reply(200, image)


def link_viewer(root: Path, port: int) -> None:
    """Enable Cycles only in a separate static site copy, keeping the checkout portable."""
    source = ROOT / "reports/three.html"
    target = root / "reports/three.html"
    if target.resolve() == source.resolve() or not target.is_file() or target.is_symlink():
        raise ValueError("Expected a separate, existing published copy of reports/three.html")
    marker = '<meta name="cycles-port" content="0"'
    html = source.read_text(encoding="utf-8")
    if html.count(marker) != 1:
        raise ValueError("Regenerate the offline viewer with just three")
    with tempfile.NamedTemporaryFile(
        dir=target.parent, delete=False, mode="w", encoding="utf-8"
    ) as out:
        out.write(html.replace(marker, f'<meta name="cycles-port" content="{port}"'))
    Path(out.name).replace(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path, help="Local TOML with origin and port")
    parser.add_argument(
        "--link", type=Path, help="Update the viewer in this static site copy and exit"
    )
    args = parser.parse_args()
    settings = Settings(**tomllib.loads(args.config.read_text()))
    if args.link:
        link_viewer(args.link, settings.port)
        return
    with Server(settings) as server:
        print(
            f"Accepting still requests from {settings.origin} on port {settings.port}", flush=True
        )
        server.serve_forever()


if __name__ == "__main__":
    main()
