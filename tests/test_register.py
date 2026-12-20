import csv
from collections import Counter
from pathlib import Path

import pytest

from barrier.register import FIELDS, RIG_MEASUREMENTS, TEMPLATE, check, generate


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


def test_previous_register_still_validates_without_changing_the_working_copy(tmp_path):
    rows = read_template()
    for row in rows:
        for name in (*RIG_MEASUREMENTS, "field_rigging_evidence_ref"):
            del row[name]
    rows[0].update(field_line_id="B-02", field_evidence_ref="dive.pdf", field_chain_m="13")
    path = tmp_path / "old.csv"
    save(path, rows)
    before = path.read_bytes()
    assert check(path) == 1
    with pytest.raises(FileExistsError):
        generate(path)
    assert path.read_bytes() == before
    rows[0]["horizontal_offset_m"] = "11.4"
    save(path, rows)
    with pytest.raises(ValueError, match="changed horizontal_offset_m"):
        check(path)


def test_rig_measurements_are_distinct_and_require_evidence(tmp_path):
    path = tmp_path / "copy.csv"
    rows = read_template()
    rows[0].update(
        field_bridle_upper_m="1.09",
        field_bridle_lower_m="1.17",
        field_eye_to_stack_midpoint_m="0.39",
        field_upper_eye_to_stack_midpoint_m="0.21",
        field_buoy_displacement_L="45",
        field_post_flotation_L_per_m="17",
        field_rigging_evidence_ref="rigging.pdf p. 3",
    )
    rows[1].update(field_evidence_ref="post.jpg", field_post_flotation_L_per_m="0")
    save(path, rows)
    assert check(path) == 2
    rows[0]["field_rigging_evidence_ref"] = " "
    save(path, rows)
    with pytest.raises(ValueError, match="field_rigging_evidence_ref"):
        check(path)


def test_partial_rig_columns_still_check_each_number(tmp_path):
    path = tmp_path / "copy.csv"
    rows = read_template()
    for row in rows:
        del row["field_rigging_evidence_ref"]
    rows[0].update(field_evidence_ref="obs.pdf", field_bridle_upper_m="1.20")
    save(path, rows)
    assert check(path) == 1
    for name, value in zip(
        RIG_MEASUREMENTS, ("-1", "nan", "0.4 m", "-0.1", "inf", "-3"), strict=True
    ):
        rows[0][name] = value
    save(path, rows)
    with pytest.raises(ValueError) as exc:
        check(path)
    for key in RIG_MEASUREMENTS:
        assert key in str(exc.value)
