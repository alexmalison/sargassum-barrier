"""Create or check a field copy of the April 2026 surface waypoint register."""

import argparse
import csv
import io
import json
import math
from datetime import date
from pathlib import Path

from .bed import Bed
from .scene import SPEC
from .survey import EXTENSION, MAIN, read_marks, surface_fixes

TEMPLATE = Path("data/templates/field-verification.csv")
BASE_FIELDS = (
    "field_date",
    "field_observed_role",
    "field_status",
    "field_evidence_ref",
    "field_anchor_id",
    "field_anchor_lon_deg",
    "field_anchor_lat_deg",
    "field_depth_m",
    "field_depth_datum",
    "field_line_id",
    "field_attachment_id",
    "field_attachment_lon_deg",
    "field_attachment_lat_deg",
    "field_attachment_chainage_m",
    "field_chainage_basis",
    "field_position_method",
    "field_uncertainty_m",
    "field_rope_m",
    "field_chain_m",
    "field_rigging",
    "field_notes",
)
RIG_MEASUREMENTS = (
    "field_bridle_upper_m",
    "field_bridle_lower_m",
    "field_eye_to_stack_midpoint_m",
    "field_upper_eye_to_stack_midpoint_m",
    "field_buoy_displacement_L",
    "field_post_flotation_L_per_m",
)
FIELDS = (*BASE_FIELDS, *RIG_MEASUREMENTS, "field_rigging_evidence_ref")
Row = dict[str, str | float | None]


def mark_key(line: str, label: str) -> str:
    return f"HMB202604-{line}-{label}"


def reference_rows() -> dict[str, Row]:
    layout = json.loads(SPEC.read_text())["user_reported_layout"]
    length = layout["approximate_rope_length_m"] + layout["chain_length_m"]
    lines = {MAIN: "main", EXTENSION: "extension"}
    rows: dict[str, Row] = {}
    for p in surface_fixes(read_marks(), Bed()):
        line = lines[p.layer]
        key = mark_key(line, p.label)
        if not p.label or key in rows:
            raise ValueError(f"Empty or repeated waypoint label in {p.layer}: {p.label!r}")
        flag = ""
        if p.role == "candidate":
            flag = "yes" if p.offset_m > length else "no"
        rows[key] = {
            "mark_key": key,
            "source_label": p.label,
            "source_layer": p.layer,
            "source_date": p.date_recorded,
            "role_heuristic": p.role,
            "reference_line": line,
            "surface_lon_deg": p.longitude,
            "surface_lat_deg": p.latitude,
            "nearest_chainage_m": p.chainage_m,
            "horizontal_offset_m": p.offset_m,
            "satellite_depth_m": p.satellite_depth_m,
            "reported_leg_m": length,
            "candidate_over_length": flag,
        }
    return rows


def generate(output: Path = TEMPLATE) -> None:
    rows = reference_rows()
    buffer = io.StringIO()
    writer = csv.DictWriter(
        buffer,
        fieldnames=[*next(iter(rows.values())), *FIELDS],
        quoting=csv.QUOTE_NONNUMERIC,
        lineterminator="\n",
    )
    writer.writeheader()
    writer.writerows(rows.values())
    data = buffer.getvalue().encode("utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        with output.open("xb") as stream:
            stream.write(data)
    except FileExistsError:
        if output.read_bytes() != data:
            raise FileExistsError(f"Preserving {output}. Use --output with a new path.") from None


def _number(value: str) -> float:
    try:
        return float(value)
    except ValueError:
        return math.nan


def _field_errors(row: dict[str, str]) -> list[str]:
    errors = []
    if day := row["field_date"]:
        try:
            if date.fromisoformat(day).isoformat() != day:
                raise ValueError
        except ValueError:
            errors.append("field_date must use YYYY-MM-DD")
    for item in ("anchor", "attachment"):
        lon = row[f"field_{item}_lon_deg"]
        lat = row[f"field_{item}_lat_deg"]
        if (lon or lat) and not (-87.4 < _number(lon) < -87.2 and 20.3 < _number(lat) < 20.5):
            errors.append(f"expected paired {item} longitude and latitude near Akumal")
    for name in (
        "field_depth_m",
        "field_uncertainty_m",
        "field_rope_m",
        "field_chain_m",
        *RIG_MEASUREMENTS,
    ):
        if row[name] and not 0 <= _number(row[name]) < math.inf:
            errors.append(f"{name} must be finite and nonnegative")
    if any(row[name] for name in RIG_MEASUREMENTS) and not (
        row["field_rigging_evidence_ref"] or row["field_evidence_ref"]
    ):
        errors.append(
            "cite bridle or flotation measurements in field_rigging_evidence_ref or field_evidence_ref"
        )
    if row["field_depth_m"] and not row["field_depth_datum"]:
        errors.append("record field_depth_datum for the measured depth")
    if value := row["field_attachment_chainage_m"]:
        if not math.isfinite(_number(value)) or not row["field_chainage_basis"]:
            errors.append("expected finite attachment chainage and field_chainage_basis")
    ids = ("field_anchor_id", "field_line_id", "field_attachment_id")
    if any(row[name] for name in ids) and not row["field_evidence_ref"]:
        errors.append("reference the evidence for assigned IDs in field_evidence_ref")
    return errors


def check(path: Path) -> int:
    """Validate the reference data and entered observations. Return the number of edited rows."""
    expected = reference_rows()
    required = {*next(iter(expected.values())), *BASE_FIELDS}
    seen: set[str] = set()
    errors = []
    edited = 0
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        names = reader.fieldnames or []
        if len(set(names)) != len(names) or not required.issubset(names):
            raise ValueError("Missing or duplicate column names. Keep the original headers.")
        for row in reader:
            where = f"Row {reader.line_num}"
            if None in row or None in row.values():
                errors.append(f"{where}: wrong number of cells")
                continue
            key = row["mark_key"]
            if key not in expected or key in seen:
                errors.append(f"{where}: unknown or duplicate mark_key {key!r}")
                continue
            seen.add(key)
            for name, value in expected[key].items():
                actual = row[name]
                same = (
                    _number(actual) == value
                    if isinstance(value, (float, int))
                    else actual == (value or "")
                )
                if not same:
                    errors.append(f"{where}: {key} has changed {name}")
            fields = {name: row.get(name, "").strip() for name in FIELDS}
            if any(fields.values()):
                edited += 1
                errors.extend(f"{where}: {key} {msg}" for msg in _field_errors(fields))
    if missing := expected.keys() - seen:
        errors.append("Missing mark_key entries: " + ", ".join(sorted(missing)))
    if errors:
        raise ValueError("\n".join(errors))
    return edited


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--output", type=Path, default=TEMPLATE, help="Write a new blank register")
    action.add_argument("--check", type=Path, help="Read and validate an existing field copy")
    args = parser.parse_args()
    try:
        if args.check:
            edited = check(args.check)
            print(f"Register checks passed. {edited} rows with field entries.")
        else:
            generate(args.output)
            print(args.output)
    except (ValueError, csv.Error, OSError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
