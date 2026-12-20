import csv
from collections import Counter
from pathlib import Path

import pytest

from barrier.register import FIELDS, TEMPLATE, check, generate


def read_template() -> list[dict[str, str]]:
    with TEMPLATE.open(newline="") as stream:
        return list(csv.DictReader(stream))


def save(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def test_template_is_reproducible_and_leaves_assignments_blank(tmp_path):
    copy = tmp_path / "template.csv"
    generate(copy)
    assert copy.read_bytes() == TEMPLATE.read_bytes()
    assert check(copy) == 0
    rows = read_template()
    assert len(rows) == len({r["mark_key"] for r in rows}) == 68
    assert all(not row[name] for row in rows for name in FIELDS)
    assert Counter(r["candidate_over_length"] for r in rows) == {"yes": 31, "no": 27, "": 10}
    for row in rows:
        if row["role_heuristic"] == "candidate":
            assert (row["candidate_over_length"] == "yes") == (
                float(row["horizontal_offset_m"]) > 35
            )
        else:
            assert row["candidate_over_length"] == ""
    by_id = {r["source_label"]: r for r in rows}
    assert by_id["86.0"]["mark_key"] == "HMB202604-main-86.0"
    assert by_id["86F"]["source_date"] == "2023-07-23"
    assert by_id["33"]["reference_line"] == "extension"
    assert by_id["33"]["satellite_depth_m"] == "9.5"


def test_reordered_partial_observations_and_shared_ids_survive_generation(tmp_path):
    copy = tmp_path / "working.csv"
    rows = read_template()[::-1]
    for row in rows[:2]:
        row.update(field_evidence_ref="survey.csv", field_anchor_id="shared", field_rope_m="50")
    rows[1].update(
        field_date="2026-12-03", field_depth_m="7", field_depth_datum="local water surface"
    )
    save(copy, rows)
    original = copy.read_bytes()
    assert check(copy) == 2
    with pytest.raises(FileExistsError, match="Preserving"):
        generate(copy)
    assert original == copy.read_bytes()


def test_check_reports_lost_keys_numeric_label_coercion_and_invalid_observations(tmp_path):
    copy = tmp_path / "working.csv"
    rows = read_template()
    next(r for r in rows if r["source_label"] == "86.0")["source_label"] = "86"
    rows[1]["mark_key"] = rows[0]["mark_key"]
    rows[2].update(
        field_date="2026-02-30",
        field_anchor_lon_deg="-87.3",
        field_attachment_lat_deg="-87.3",
        field_attachment_lon_deg="20.4",
        field_anchor_id="missing-evidence",
        field_chain_m="-1",
        field_depth_m="NaN",
        field_attachment_chainage_m="7.5",
    )
    save(copy, rows)
    with pytest.raises(ValueError) as raised:
        check(copy)
    for problem in (
        "duplicate mark_key",
        "Missing mark_key",
        "changed source_label",
        "field_date",
        "paired anchor",
        "paired attachment",
        "field_evidence_ref",
        "field_chain_m",
        "field_depth_m",
        "field_chainage_basis",
    ):
        assert problem in str(raised.value)
