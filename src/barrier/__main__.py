"""Command-line entry point for the survey tools."""

import argparse
from pathlib import Path

from .bed import Bed, comparison, soundings
from .scene import SPEC, prepare
from .survey import export, overview, read_marks


def main() -> None:
    parser = argparse.ArgumentParser(description="Half Moon Bay site survey")
    parser.add_argument(
        "command", choices=("overview", "export", "scene"), nargs="?", default="overview"
    )
    command = parser.parse_args().command
    marks, bed = read_marks(), Bed()
    if command == "overview":
        print(overview(marks, bed, SPEC))
        stats = comparison(soundings(bed))
        print(
            f"{stats['overlap']}/{stats['soundings']} echo soundings overlap the 4 m raster. "
            f"Mean absolute difference {stats['mae_m']} m."
        )
    elif command == "export":
        export(marks, bed, Path("data/derived"))
    else:
        print(prepare(marks, bed, Path("build")))


if __name__ == "__main__":
    main()
