"""Time-domain chain and polyester moorings, coupled at the floating screen."""

import math
from pathlib import Path

import moordyn
import numpy as np

STATIONS = (0, 1, 2, 3, 4, 2)
IDS = ("O1", "O2", "O3", "O4", "O5", "I1")


def deck(config: dict, depth: float, max_step: float) -> str:
    """Six two-part moorings at five stations, with opposing legs at the centre."""
    spacing = config["spacing_m"]
    offset = config["horizontal_offset_m"]
    rope, chain = config["rope"], config["chain"]
    rows = [
        "--------------------------- MoorDyn v2 -----------------------------------",
        "Akumal illustrative reach. Assumed geometry and generic properties.",
        "--------------------------- LINE TYPES -----------------------------------",
        "TypeName   Diam    Mass/m   EA     BA/-zeta   EI    Cd    Ca   CdAx   CaAx",
        "(name)     (m)     (kg/m)   (N)    (N-s/-)    (-)   (-)   (-)  (-)    (-)",
    ]
    for name, line in [("chain", chain), ("rope", rope)]:
        rows.append(
            f"{name} {line['diameter_m']} {line['mass_kg_m']} {line['ea_N']} "
            f"-{line['damping_ratio']} 0 1.2 1 0.1 0"
        )
    rows.extend(
        [
            "--------------------------- POINTS ---------------------------------------",
            "ID Type X Y Z Mass Volume CdA Ca",
            "(-) (-) (m) (m) (m) (kg) (m^3) (m^2) (-)",
        ]
    )
    for i, station in enumerate(STATIONS, 1):
        x = spacing * station
        sign = 1 if i == len(STATIONS) else -1
        rows.append(f"{i} Fixed {x} {sign * offset} {-depth} 0 0 0 0")
    for i, station in enumerate(STATIONS, 1):
        sign = 1 if i == len(STATIONS) else -1
        y = sign * (offset - 0.99 * config["chain_m"])
        rows.append(
            f"{6 + i} Free {spacing * station} {y} {-depth} {config['junction_mass_kg']} 0 0.01 0"
        )
    for i in range(5):
        rows.append(f"{13 + i} Coupled {spacing * i} 0 0 0 0 0 0")
    rows.extend(
        [
            "--------------------------- LINES ----------------------------------------",
            "ID LineType AttachA AttachB UnstrLen NumSegs LineOutputs",
            "(-) (-) (-) (-) (m) (-) (-)",
        ]
    )
    for i, station in enumerate(STATIONS, 1):
        rows.append(f"{2 * i - 1} chain {i} {6 + i} {config['chain_m']} {chain['elements']} -")
        rows.append(f"{2 * i} rope {6 + i} {13 + station} {config['rope_m']} {rope['elements']} -")
    rows.extend(
        [
            "--------------------------- OPTIONS --------------------------------------",
            "0 writeLog",
            f"{max_step:.17g} dtM",
            f"{depth} WtrDpth",
            f"{config['seawater_kg_m3']} WtrDnsty",
            f"{config['g_m_s2']} g",
            "500000 kBot",
            "30000 cBot",
            "0.5 dtIC",
            "10 TmaxIC",
            "0.01 threshIC",
            "1 disableOutTime",
            "---------------------------- END -----------------------------------------",
        ]
    )
    return "\n".join(rows) + "\n"


class Moorings:
    def __init__(self, directory: Path, config: dict, depth: float, max_step: float):
        source = directory / "lines.txt"
        source.write_text(deck(config, depth, max_step))
        self.system = moordyn.Create(str(source))
        if not self.system:
            raise RuntimeError("MoorDyn could not load the moorings")
        try:
            moordyn.SetLogLevel(self.system, 3)
            if moordyn.NCoupledDOF(self.system) != 15:
                raise ValueError("Expected five coupled points")
            x = [float(coord) for i in range(5) for coord in (config["spacing_m"] * i, 0, 0)]
            if moordyn.Init(self.system, x, [0.0] * 15) != 0:
                raise RuntimeError("MoorDyn initialisation failed")
            self.lines = [
                (moordyn.GetLine(self.system, 2 * i + 1), moordyn.GetLine(self.system, 2 * i + 2))
                for i in range(6)
            ]
        except BaseException:
            self.close()
            raise

    def step(
        self, positions: np.ndarray, velocities: np.ndarray, time: float, step: float
    ) -> np.ndarray:
        values = moordyn.Step(
            self.system, positions.flatten().tolist(), velocities.flatten().tolist(), time, step
        )
        return np.asarray(values).reshape((5, 3))

    def top_tensions(self) -> list[float]:
        return [
            math.hypot(*moordyn.GetLineNodeTen(rope, moordyn.GetLineN(rope)))
            for _, rope in self.lines
        ]

    def snapshot(self) -> list[dict]:
        output = []
        for name, (chain, rope) in zip(IDS, self.lines, strict=True):
            end = moordyn.GetLineN(chain)
            coords = [moordyn.GetLineNodePos(chain, i) for i in range(end + 1)]
            coords.extend(
                moordyn.GetLineNodePos(rope, i) for i in range(1, moordyn.GetLineN(rope) + 1)
            )
            at_anchor = moordyn.GetLineNodeTen(chain, 0)
            at_top = moordyn.GetLineNodeTen(rope, moordyn.GetLineN(rope))
            output.append(
                {
                    "id": name,
                    "chain_end": end,
                    "nodes": np.round(coords, 3).tolist(),
                    "tension_N": round(math.hypot(*at_top), 1),
                    "anchor_N": round(math.hypot(*at_anchor), 1),
                    "anchor_horizontal_N": round(math.hypot(*at_anchor[:2]), 1),
                    "anchor_vertical_N": round(at_anchor[2], 1),
                    "top_vertical_N": round(-at_top[2], 1),
                }
            )
        return output

    def close(self):
        moordyn.Close(self.system)
