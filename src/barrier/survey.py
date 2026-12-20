"""Read a My Maps export without turning a surface waypoint into an anchor fix."""

import json
import math
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

from shapely.geometry import LineString, Point

from .bed import PROJECT, Bed, soundings, write_table
from .observations import laser_fixes

SOURCE = Path("data/site/hmb-anchors-april-2026.kml")
MAIN = "HMB Barrier Anchors"
EXTENSION = "Extension Anchors"


@dataclass(frozen=True)
class Mark:
    layer: str
    label: str
    coords: tuple[tuple[float, float], ...]
    recorded: str
    raw_altitude: float | None

    @property
    def xy(self) -> list[tuple[float, float]]:
        return [PROJECT.transform(lon, lat) for lon, lat in self.coords]

    @property
    def is_point(self) -> bool:
        return len(self.coords) == 1

    @property
    def role(self) -> str:
        if not self.is_point:
            return "line"
        if re.fullmatch(r"\d+(?:\.0|[BF])?", self.label):
            return "candidate"
        if re.fullmatch(r"E\d+", self.label):
            return "station"
        return "unclassified"


def read_marks(path: Path = SOURCE) -> list[Mark]:
    root = ET.parse(path)
    marks: list[Mark] = []
    for folder in root.findall(".//{*}Folder"):
        layer = folder.findtext("{*}name", "").strip()
        for place in folder.findall("{*}Placemark"):
            name = place.findtext("{*}name", "").strip()
            point = place.find("{*}Point")
            line = place.find("{*}LineString")
            if (point is None) == (line is None):
                raise ValueError(f"Expected one Point or LineString for {layer} / {name}")
            geom = point if point is not None else line
            assert geom is not None
            values = [
                tuple(map(float, s.split(","))) for s in geom.findtext("{*}coordinates", "").split()
            ]
            if (point is not None and len(values) != 1) or (line is not None and len(values) < 2):
                raise ValueError(f"Invalid coordinate count for {name}")
            for v in values:
                if len(v) not in (2, 3) or not all(map(math.isfinite, v)):
                    raise ValueError(f"Invalid coordinate in {name}")
                # Reject a swapped axis or a different Half Moon Bay before projection.
                if not (-87.4 < v[0] < -87.2 and 20.3 < v[1] < 20.5):
                    raise ValueError(f"Outside Akumal. Check longitude, latitude for {name}")
            recorded = place.findtext('.//{*}Data[@name="Date_Recorded"]/{*}value', "")
            altitude = values[0][2] if point is not None and len(values[0]) == 3 else None
            marks.append(Mark(layer, name, tuple((v[0], v[1]) for v in values), recorded, altitude))
    if len(marks) != len(root.findall(".//{*}Placemark")) or not marks:
        raise ValueError("Expected a nonempty export with one folder per layer")
    return marks


def reference_lines(marks: list[Mark]) -> dict[str, LineString]:
    """Match only the two drawn alignments. Retain the other six lines separately."""
    result = {}
    for layer, label in [(MAIN, "Main Barrier"), (EXTENSION, "")]:
        alignments = [m for m in marks if m.layer == layer and m.label == label and not m.is_point]
        if len(alignments) != 1:
            raise ValueError(f"Check the source alignment for {layer}")
        result[layer] = LineString(sorted_ends_south_first(alignments[0].xy))
    return result


def sorted_ends_south_first(xy: list[tuple[float, float]]) -> list[tuple[float, float]]:
    return xy if xy[0][1] < xy[-1][1] else xy[::-1]


@dataclass(frozen=True)
class SurfaceFix:
    layer: str
    label: str
    role: str
    date_recorded: str
    longitude: float
    latitude: float
    easting_m: float
    northing_m: float
    kml_altitude_raw: float | None
    chainage_m: float
    offset_m: float
    satellite_depth_m: float | None


def surface_fixes(marks: list[Mark], bed: Bed) -> list[SurfaceFix]:
    lines = reference_lines(marks)
    fixes = []
    for mark in marks:
        if not mark.is_point:
            continue
        x, y = mark.xy[0]
        p = Point(x, y)
        ref = lines[mark.layer]
        fixes.append(
            SurfaceFix(
                mark.layer,
                mark.label,
                mark.role,
                mark.recorded,
                *mark.coords[0],
                round(x, 3),
                round(y, 3),
                mark.raw_altitude,
                round(ref.project(p), 3),
                round(ref.distance(p), 3),
                bed.depth(x, y),
            )
        )
    return fixes


def profiles(marks: list[Mark], bed: Bed, step_m: int = 4) -> list[dict]:
    if step_m <= 0:
        raise ValueError("Expected a positive station interval")
    rows = []
    for name, line in reference_lines(marks).items():
        for chainage in [*range(0, math.ceil(line.length), step_m), line.length]:
            point = line.interpolate(chainage)
            rows.append(
                {
                    "layer": name,
                    "chainage_m": round(chainage, 3),
                    "easting_m": round(point.x, 3),
                    "northing_m": round(point.y, 3),
                    "satellite_depth_m": bed.depth(point.x, point.y),
                }
            )
    return rows


def laser_comparison(marks: list[Mark], bed: Bed) -> list[dict]:
    """Keep every return and its source row, including those hidden by the view filter."""
    lines = reference_lines(marks)
    rows = []
    for fix in laser_fixes(minimum_confidence=0):
        x, y = fix["easting_m"], fix["northing_m"]
        d = bed.depth(x, y)
        p = Point(x, y)
        rows.append(
            {
                "source_row": fix["source_row"],
                "pass_date": fix["pass_date"],
                "confidence": fix["confidence"],
                "displayed": fix["confidence"] >= 0.8,
                "easting_m": round(x, 3),
                "northing_m": round(y, 3),
                "laser_z_relative_to_surface_m": fix["z_m"],
                "satellite_depth_m": d,
                "satellite_minus_laser_z_m": None if d is None else round(-d - fix["z_m"], 5),
                "main_offset_m": round(lines[MAIN].distance(p), 3),
                "extension_offset_m": round(lines[EXTENSION].distance(p), 3),
            }
        )
    return rows


def export(marks: list[Mark], bed: Bed, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    fixes = surface_fixes(marks, bed)
    write_table(dest / "surface-gps.csv", [asdict(fix) for fix in fixes])
    write_table(dest / "alignment-profiles.csv", profiles(marks, bed))
    write_table(dest / "sounding-comparison.csv", soundings(bed))
    write_table(dest / "laser-comparison.csv", laser_comparison(marks, bed))
    features = []
    points = iter(fixes)
    for i, m in enumerate(marks):
        if m.is_point:
            props = asdict(next(points))
            geometry = {"type": "Point", "coordinates": m.coords[0]}
        else:
            props = {
                "layer": m.layer,
                "label": m.label,
                "role": "line",
                "length_m": round(LineString(m.xy).length, 3),
            }
            geometry = {"type": "LineString", "coordinates": m.coords}
        features.append({"type": "Feature", "id": i, "properties": props, "geometry": geometry})
    data = {"type": "FeatureCollection", "features": features}
    (dest / "hmb-surface.geojson").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def overview(marks: list[Mark], bed: Bed, inputs: Path) -> str:
    data = json.loads(inputs.read_text())
    layout = data["user_reported_layout"]
    length = layout["approximate_rope_length_m"] + layout["chain_length_m"]
    fixes = surface_fixes(marks, bed)
    candidates = [p for p in fixes if p.role == "candidate"]
    lines = reference_lines(marks)
    return "\n".join(
        [
            "Half Moon Bay, Akumal | April 2026 surface GPS",
            f"{len(fixes)} markers and {len(marks) - len(fixes)} lines in the map",
            f"{len(candidates)} candidate IDs, {sum(p.role == 'station' for p in fixes)} E stations, "
            f"{sum(p.role == 'unclassified' for p in fixes)} other markers",
            f"Drawn main line {lines[MAIN].length:.1f} m | separate extension {lines[EXTENSION].length:.1f} m",
            f"Reported scenario {layout['length_m']} m, {length} m nominal moorings",
            f"{sum(p.offset_m > length for p in candidates)} candidate GPS positions farther than "
            f"{length} m from their layer's reference line in plan view.",
            "Offsets are map checks only. Active connections, depths and installed lengths need confirmation.",
        ]
    )
