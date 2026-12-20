import pytest

from barrier.laboratory import ROOT, export, panels, patches, ropes


def test_forces_keep_both_area_conventions_and_their_case_ids(tmp_path):
    measured = patches(ROOT / "wang-sargassum-drag-v2.xlsx")
    assert len({(r["case"], r["patch"]) for r in measured}) == len(measured) == 16
    row = next(r for r in measured if r["case"] == "W4" and r["patch"] == "Large")
    assert (row["drag_N"], row["cd_frontal"], row["cd_side"]) == (0.3047, 0.394, 0.313)
    export(tmp_path)
    for name in ("patch-drag.csv", "screen-drag.csv", "rope-stiffness.csv"):
        assert (tmp_path / name).read_bytes() == (ROOT / name).read_bytes()


def test_analogue_normalization_uses_gross_area_and_fractional_strain():
    for row in panels():
        expected = 0.5 * 998.2 * 0.25 * row["speed_m_s"] ** 2 * row["cd_outline"]
        assert expected == pytest.approx(row["drag_N"], abs=0.0001)
    twisted = next(r for r in ropes() if r["diameter_mm"] == 22 and r["product"] == "GeoTwist")
    assert twisted["dry_kg_m"] == 0.367
    assert twisted["secant_spliced_basis_kN"] == 245.0
    assert twisted["secant_linear_basis_kN"] == 272.225
