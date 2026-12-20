"""Decode both films and check duration, cadence and the synchronized solver timeline."""

import json
import subprocess
from fractions import Fraction
from pathlib import Path

from barrier.film import IRREGULAR, REPORT, timeline
from barrier.simulate import DESTINATION


def check(path: Path, source: Path):
    data = timeline(json.loads(source.read_text()))
    fps = data["fps"]
    samples = len(data["samples"])
    streams = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v",
                "-show_entries",
                "stream=codec_name,width,height,avg_frame_rate,nb_frames,duration,pix_fmt",
                "-of",
                "json",
                path,
            ]
        )
    )["streams"]
    [stream] = streams
    if (
        stream["codec_name"] != "h264"
        or stream["pix_fmt"] != "yuv420p"
        or Fraction(stream["avg_frame_rate"]) != fps
        or int(stream["nb_frames"]) != samples
        or abs(float(stream["duration"]) - samples / fps) > 1e-5
    ):
        raise ValueError(f"{path}: unexpected film settings or sample count")
    decoded = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-xerror", "-i", path, "-map", "0:v:0", "-f", "framemd5", "-"],
        text=True,
    )
    rows = [line.split(",") for line in decoded.splitlines() if not line.startswith("#")]
    if (
        len(rows) != samples
        or any(int(row[2]) != i or int(row[3]) != 1 for i, row in enumerate(rows))
        or len({row[-1].strip() for row in rows}) != samples
    ):
        raise ValueError(f"{path}: missing, repeated or irregularly timed frames")
    print(f"{path} · {stream['width']} × {stream['height']} · {samples} unique frames at {fps} fps")


if __name__ == "__main__":
    check(REPORT.with_suffix(".mp4"), DESTINATION / "case1.json")
    check(REPORT.with_name("irregular.mp4"), IRREGULAR)
