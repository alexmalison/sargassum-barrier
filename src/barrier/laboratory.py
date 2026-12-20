"""Extract analogue measurements using explicit force, reference area and stiffness units."""

from pathlib import Path

from openpyxl import load_workbook

from .bed import write_table

ROOT = Path("data/laboratory")

# Liu et al., 10.3390/computation14010004, measurement values in section 3.
NETS = (
    (0.211, 0.90, 31.72),
    (0.366, 0.50, 19.52),
    (0.366, 1.10, 83.11),
    (0.787, 0.50, 42.02),
    (0.787, 0.90, 125.52),
)

# Gleistein polyester catalogues. Diameter, kg/100 m, spliced and linear break in kN.
ROPES = {
    "GeoTwist": (0.04, [(20, 30.30, 84, 93.33), (22, 36.70, 98, 108.89), (24, 43.70, 115, 127.78)]),
    "GeoTwin": (0.02, [(20, 30, 85, 94.44), (22, 37.30, 99, 110), (24, 43.40, 115, 127.78)]),
}


def patches(path: Path) -> list[dict]:
    """Join water-only forces in Figure 6 with the two Cd definitions in Figure 7."""
    book = load_workbook(path, data_only=True, read_only=True)
    try:
        drag = list(book["Figure 6"].values)
        coeff = list(book["Figure 7"].values)
    finally:
        book.close()
    labels = ("Small", "Medium", "Large", "Medium-L")
    if any(
        list(row[start : start + 4]) != list(labels)
        for row, start in [(drag[2], 1), (coeff[2], 2), (coeff[10], 2)]
    ):
        raise ValueError("Unexpected patch sizes in Wang Figures 6 and 7")
    rows = []
    for n in range(4):
        force, front, side = drag[n + 3], coeff[n + 3], coeff[n + 11]
        if force[0] != f"W{n + 1}" or not force[0] == front[1] == side[1]:
            raise ValueError("Mismatched water case in Wang Figures 6 and 7")
        for i, name in enumerate(labels):
            if front[2 + i] != side[2 + i]:
                raise ValueError("Reynolds numbers differ between the two area definitions")
            rows.append(
                {
                    "case": force[0],
                    "patch": name,
                    "speed_m_s": force[1 + i],
                    "drag_N": force[5 + i],
                    "drag_sd_N": force[9 + i],
                    "Re_water": front[2 + i],
                    "cd_frontal": front[6 + i],
                    "cd_frontal_sd": front[10 + i],
                    "cd_side": side[6 + i],
                    "cd_side_sd": side[10 + i],
                }
            )
    return rows


def panels() -> list[dict]:
    rho, area = 998.2, 0.5 * 0.5
    return [
        {
            "solidity": solidity,
            "speed_m_s": speed,
            "drag_N": drag,
            "density_kg_m3": rho,
            "outline_area_m2": area,
            "cd_outline": round(2 * drag / (rho * area * speed**2), 6),
        }
        for solidity, speed, drag in NETS
    ]


def ropes() -> list[dict]:
    return [
        {
            "product": name,
            "diameter_mm": diameter,
            "dry_kg_m": round(mass / 100, 4),
            "break_spliced_kN": spliced,
            "break_linear_kN": linear,
            "strain_at_10pct": strain,
            "secant_spliced_basis_kN": round(0.1 * spliced / strain, 3),
            "secant_linear_basis_kN": round(0.1 * linear / strain, 3),
        }
        for name, (strain, sizes) in ROPES.items()
        for diameter, mass, spliced, linear in sizes
    ]


def export(out: Path = ROOT):
    out.mkdir(parents=True, exist_ok=True)
    write_table(out / "patch-drag.csv", patches(ROOT / "wang-sargassum-drag-v2.xlsx"))
    write_table(out / "screen-drag.csv", panels())
    write_table(out / "rope-stiffness.csv", ropes())


if __name__ == "__main__":
    export()
