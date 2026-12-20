import csv
import hashlib
import importlib.util
import io
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / "data" / "history"
spec = importlib.util.spec_from_file_location(
    "fetch_references", ROOT / "scripts" / "fetch_references.py"
)
assert spec and spec.loader
fetch = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = fetch
spec.loader.exec_module(fetch)

PDF = b"%PDF-1.6 body"
WARNING = b"""<!DOCTYPE html><html><body>
<form id="download-form" action="https://drive.usercontent.google.com/download" method="get">
<input type="hidden" name="id" value="abc123">
<input type="hidden" name="export" value="download">
<input type="hidden" name="confirm" value="t">
<input type="hidden" name="uuid" value="u-1">
</form></body></html>"""


class Response(io.BytesIO):
    def __init__(self, data: bytes, url: str) -> None:
        super().__init__(data)
        self.url = url

    def geturl(self) -> str:
        return self.url


class Opener:
    def __init__(self, replies: list[bytes]) -> None:
        self.replies = replies
        self.urls: list[str] = []

    def open(self, url: str, timeout: float = 0) -> Response:
        self.urls.append(url)
        return Response(self.replies[len(self.urls) - 1], url)


def item(data: bytes, **extra) -> dict:
    return {
        "id": "sample",
        "path": "filings/sample.pdf",
        "url": "https://drive.google.com/file/d/abc123/view",
        "media_type": "application/pdf",
        "sha256": hashlib.sha256(data).hexdigest(),
        **extra,
    }


def test_manifest_entries_are_complete_and_public():
    manifest = fetch.load_manifest()
    files = manifest["files"]
    assert len({entry["id"] for entry in files}) == len(files)
    assert len({entry["path"] for entry in files}) == len(files)
    for entry in files:
        assert re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]), entry["id"]
        assert entry["bytes"] > 0
        assert entry["title"] and entry["rights"]
        for key in ("url", "download_url", "found_on"):
            assert entry.get(key, "https://").startswith("https://"), entry["id"]
        target = fetch.destination(fetch.DOWNLOADS, entry["path"])
        assert target.name != "barrier-inputs-with-source.json"
    text = (ROOT / "references" / "manifest.json").read_text(encoding="utf-8")
    assert "/home/" not in text


def test_drive_viewer_links_become_direct_downloads():
    viewer = "https://drive.google.com/file/d/abc123/view?pli=1"
    legacy = "https://drive.google.com/uc?export=download&id=abc123"
    expected = "https://drive.usercontent.google.com/download?id=abc123&export=download&confirm=t"
    assert fetch.direct_url(viewer) == expected
    assert fetch.direct_url(legacy) == expected
    assert fetch.direct_url("https://example.org/a.pdf") == "https://example.org/a.pdf"


def test_drive_warning_page_is_followed(tmp_path):
    opener = Opener([WARNING, PDF])
    outcome = fetch.restore(item(PDF), opener, tmp_path)
    assert outcome.status == "downloaded"
    assert (tmp_path / "filings/sample.pdf").read_bytes() == PDF
    assert "uuid=u-1" in opener.urls[1]
    assert fetch.restore(item(PDF), Opener([]), tmp_path).status == "present"


def test_html_in_place_of_a_document_is_rejected(tmp_path):
    page = b"<!DOCTYPE html><html><body>Sign in</body></html>"
    with pytest.raises(fetch.FetchError, match="HTML page"):
        fetch.restore(item(PDF), Opener([page]), tmp_path)
    assert not (tmp_path / "filings/sample.pdf").exists()


def test_hash_mismatch_fails_only_for_pinned_files(tmp_path):
    other = b"%PDF-1.6 changed"
    with pytest.raises(fetch.FetchError, match="sha256"):
        fetch.restore(item(PDF), Opener([other]), tmp_path)
    live = item(PDF, stable=False)
    assert fetch.restore(live, Opener([other]), tmp_path).status == "changed"


def test_paths_cannot_leave_the_download_directory(tmp_path):
    with pytest.raises(fetch.FetchError):
        fetch.destination(tmp_path, "../outside.pdf")


@pytest.mark.parametrize(
    ("stem", "count"), [("anchors-proposal-2022", 53), ("anchors-2023-07", 45)]
)
def test_anchor_geojson_matches_the_table(stem, count):
    with (HISTORY / f"{stem}.csv").open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    features = json.loads((HISTORY / f"{stem}.geojson").read_text())["features"]
    assert len(rows) == len(features) == count
    for row, feature in zip(rows, features, strict=True):
        assert feature["properties"]["anchor_id"] == row["anchor_id"]
        assert feature["properties"]["role"] == row["role"]
        assert feature["geometry"]["coordinates"] == [
            float(row["wgs84_lon"]),
            float(row["wgs84_lat"]),
        ]


def test_history_sources_exist_in_the_manifest():
    known = {entry["id"] for entry in fetch.load_manifest()["files"]}
    with (HISTORY / "timeline.csv").open(newline="", encoding="utf-8") as handle:
        cited = {s for row in csv.DictReader(handle) for s in row["sources"].split()}
    facts = json.loads((HISTORY / "project-facts.json").read_text(encoding="utf-8"))
    cited |= {s for stage in facts["stages"] for s in stage["sources"]}
    for name in ("anchors-proposal-2022", "anchors-2023-07", "anchor-map-2023-layers"):
        collection = json.loads((HISTORY / f"{name}.geojson").read_text())
        cited |= set(collection["metadata"]["source_ids"])
    assert {s for s in cited if not s.startswith("https://")} <= known
