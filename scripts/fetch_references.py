"""Restore the public reference files listed in references/manifest.json."""

from __future__ import annotations

import argparse
import hashlib
import http.cookiejar
import json
import re
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "references" / "manifest.json"
DOWNLOADS = ROOT / "references" / "downloads"
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) reference-fetcher/1"
DRIVE_HOSTS = {"drive.google.com", "drive.usercontent.google.com"}
DRIVE_DOWNLOAD = "https://drive.usercontent.google.com/download"
MAX_INTERSTITIALS = 3
SIGNATURES = {
    "application/pdf": (b"%PDF",),
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/png": (b"\x89PNG\r\n\x1a\n",),
}


class FetchError(Exception):
    pass


@dataclass(frozen=True)
class Outcome:
    status: str
    detail: str = ""


class FormParser(HTMLParser):
    """Collect the action and fields of each form on a page."""

    def __init__(self) -> None:
        super().__init__()
        self.forms: list[tuple[str, dict[str, str]]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key: value or "" for key, value in attrs}
        if tag == "form":
            self.forms.append((values.get("action", ""), {}))
        elif tag == "input" and self.forms and values.get("name"):
            self.forms[-1][1][values["name"]] = values.get("value", "")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def looks_like_html(data: bytes) -> bool:
    head = data[:2048].lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    return head.startswith((b"<!doctype html", b"<html"))


def drive_file_id(url: str) -> str | None:
    parts = urllib.parse.urlsplit(url)
    if parts.hostname not in DRIVE_HOSTS:
        return None
    match = re.search(r"/file/d/([\w-]+)", parts.path)
    if match:
        return match.group(1)
    ids = urllib.parse.parse_qs(parts.query).get("id")
    return ids[0] if ids else None


def direct_url(url: str) -> str:
    """Turn a Google Drive viewer or uc link into a direct download request."""
    file_id = drive_file_id(url)
    if file_id is None:
        return url
    query = urllib.parse.urlencode({"id": file_id, "export": "download", "confirm": "t"})
    return f"{DRIVE_DOWNLOAD}?{query}"


def interstitial_url(page: bytes, base: str) -> str | None:
    """Find the confirmed download behind a Google Drive warning page."""
    text = page.decode("utf-8", "replace")
    parser = FormParser()
    parser.feed(text)
    for action, fields in parser.forms:
        if "id" in fields and ("confirm" in fields or "download" in action):
            target = urllib.parse.urljoin(base, action or base)
            fields.setdefault("confirm", "t")
            return f"{target.split('?')[0]}?{urllib.parse.urlencode(fields)}"
    match = re.search(r'href="([^"]*[?&]confirm=[^"]+)"', text)
    if match:
        return urllib.parse.urljoin(base, match.group(1).replace("&amp;", "&"))
    return None


def content_problem(data: bytes, media_type: str) -> str | None:
    if not data:
        return "empty response"
    signatures = SIGNATURES.get(media_type)
    if signatures and not data.startswith(signatures):
        kind = "an HTML page" if looks_like_html(data) else "unexpected content"
        return f"expected {media_type}, received {kind}"
    if media_type == "application/vnd.google-earth.kml+xml":
        if b"<kml" not in data[:2048]:
            return "expected KML, received something else"
    elif media_type in {"text/csv", "text/plain"} and looks_like_html(data):
        return f"expected {media_type}, received an HTML page"
    return None


def make_opener() -> urllib.request.OpenerDirector:
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    opener.addheaders = [("User-Agent", USER_AGENT), ("Accept", "*/*")]
    return opener


def download(
    opener: urllib.request.OpenerDirector, url: str, media_type: str, timeout: float
) -> bytes:
    target = direct_url(url)
    from_drive = drive_file_id(url) is not None
    data = b""
    for _ in range(MAX_INTERSTITIALS):
        try:
            with opener.open(target, timeout=timeout) as response:
                data = response.read()
                final = response.geturl()
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise FetchError(f"{target} failed, {error}") from error
        if media_type == "text/html" or not looks_like_html(data):
            break
        confirmed = interstitial_url(data, final) if from_drive else None
        if confirmed is None or confirmed == target:
            break
        target = confirmed
    problem = content_problem(data, media_type)
    if problem:
        hint = ""
        if from_drive and looks_like_html(data):
            hint = ". Check that the Drive file is still shared publicly"
        raise FetchError(f"{problem}{hint}")
    return data


def write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        handle.write(data)
        temporary = Path(handle.name)
    temporary.replace(path)


def destination(downloads: Path, relative: str) -> Path:
    path = (downloads / relative).resolve()
    if not path.is_relative_to(downloads.resolve()):
        raise FetchError(f"{relative} escapes the download directory")
    return path


def restore(
    item: dict,
    opener: urllib.request.OpenerDirector,
    downloads: Path,
    *,
    force: bool = False,
    check: bool = False,
    timeout: float = 120.0,
) -> Outcome:
    path = destination(downloads, item["path"])
    expected = item["sha256"]
    pinned = item.get("stable", True)
    if path.exists() and not force:
        if sha256(path.read_bytes()) == expected or not pinned:
            return Outcome("present")
        if check:
            return Outcome("mismatch", "local file differs from the manifest hash")
    if check:
        if path.exists():
            return Outcome("present")
        return Outcome("missing")
    data = download(opener, item.get("download_url") or item["url"], item["media_type"], timeout)
    digest = sha256(data)
    if digest != expected and pinned:
        raise FetchError(f"sha256 {digest} differs from the manifest value {expected}")
    write_atomic(path, data)
    if digest != expected:
        return Outcome("changed", "live document differs from the recorded snapshot")
    return Outcome("downloaded")


def load_manifest(path: Path = MANIFEST) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="*", help="restore only these manifest ids")
    parser.add_argument("--force", action="store_true", help="download again")
    parser.add_argument("--check", action="store_true", help="verify without network")
    parser.add_argument("--list", action="store_true", help="print ids and titles")
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--output", type=Path, default=DOWNLOADS)
    parser.add_argument("--timeout", type=float, default=120.0)
    args = parser.parse_args(argv)

    items = load_manifest(args.manifest)["files"]
    known = {item["id"] for item in items}
    unknown = sorted(set(args.ids) - known)
    if unknown:
        parser.error(f"unknown id {', '.join(unknown)}")
    if args.ids:
        items = [item for item in items if item["id"] in args.ids]
    if args.list:
        for item in items:
            print(f"{item['id']}\t{item['title']}")
        return 0

    opener = make_opener()
    failures = 0
    for item in items:
        try:
            outcome = restore(
                item,
                opener,
                args.output,
                force=args.force,
                check=args.check,
                timeout=args.timeout,
            )
        except FetchError as error:
            outcome = Outcome("failed", str(error))
        if outcome.status in {"failed", "missing", "mismatch"}:
            failures += 1
        note = f"  {outcome.detail}" if outcome.detail else ""
        print(f"{outcome.status:<10} {item['path']}{note}")
    if failures:
        print(f"{failures} of {len(items)} files need attention", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
