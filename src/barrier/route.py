"""Assumed moorings along the whole mapped barrier, with every post moving along one shoreward axis."""

import argparse
import csv
import json
import math
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import moordyn
import numpy as np
from shapely.geometry import LineString, Point

from .bed import Bed
from .bridle import Bridles, immersed_fraction
from .mooring import Moorings
from .simulate import DURATION, FPS, case_config, reach, screen_drag, wave_parameters
from .site_view import Frame, sounded
from .survey import MAIN, Mark, read_marks, reference_lines

CONFIG = Path("data/illustrative-route.json")
DESTINATION = Path("data/derived/route")
# MoorDyn has one flat bed. Each leg is lowered so that its own anchor depth meets it.
BED_MARGIN_M = 2.0
SECTION_M = 100


def barrier_line(marks: list[Mark], *, include_south_section: bool) -> LineString:
    """Mapped main barrier alignment, optionally prepending the southern Line 20 section."""
    main = reference_lines(marks)[MAIN]
    if not include_south_section:
        return main
    south = [m for m in marks if m.layer == MAIN and m.label == "Line 20" and not m.is_point]
    if len(south) != 1:
        raise ValueError("Expected one Line 20 alignment for the southern main barrier section")
    # Line 20 doubles back from the south junction to the south tip and back; take its southern tip.
    tip = min(south[0].xy, key=lambda pt: pt[1])
    return LineString([tip, *main.coords])


def _smooth_convex_arm(
    y_end: float, target_length: float, spacing: float, sign_dir: int
) -> np.ndarray:
    """Quadratic offshore-convex arc of exact arc length, sampled at integer spacing steps."""

    def arc_length(span: float) -> float:
        u = np.linspace(0.0, span, 2000)
        y = y_end * (u / span) ** 2
        return float(np.hypot(np.diff(u), np.diff(y)).sum())

    lo, hi = target_length * 0.85, target_length
    for _ in range(44):
        mid = 0.5 * (lo + hi)
        if arc_length(mid) < target_length:
            lo = mid
        else:
            hi = mid
    span = 0.5 * (lo + hi)
    u = np.linspace(0.0, span, 4000)
    y = y_end * (u / span) ** 2
    curve = LineString(np.column_stack((u, y)))
    count = round(target_length / spacing)
    distances = np.arange(1, count + 1, dtype=float) * spacing
    pts = np.array([curve.interpolate(d).coords[0] for d in distances])
    if sign_dir < 0:
        return np.column_stack((-pts[::-1, 0], pts[::-1, 1]))
    return np.column_stack((SECTION_M + pts[:, 0], pts[:, 1]))


def _anchor_centerline(
    marks: list[Mark],
    line: LineString,
    origin: np.ndarray,
    axes: np.ndarray,
    x_span: tuple[float, float],
    south_nodes: int,
    mid_count: int,
    north_nodes: int,
    spacing: float,
    excluded: set[str],
) -> np.ndarray:
    """Smooth offshore-convex 750 m curve centered between offshore and inshore anchor coordinates."""
    off_pts, in_pts = [], []
    for mark in marks:
        if (
            mark.layer == MAIN
            and mark.is_point
            and mark.role == "candidate"
            and mark.label not in excluded
        ):
            east, north = mark.xy[0]
            ax, ay = (np.array([east, north]) - origin) @ axes.T
            foot = np.array(line.interpolate(line.project(Point(east, north))).coords[0])
            _, fy = (foot - origin) @ axes.T
            (in_pts if ay > fy else off_pts).append((float(ax), float(ay)))
    off_pts.sort()
    in_pts.sort()
    ox, oy = np.array([p[0] for p in off_pts]), np.array([p[1] for p in off_pts])
    ix, iy = np.array([p[0] for p in in_pts]), np.array([p[1] for p in in_pts])
    xs = np.linspace(x_span[0], x_span[1], 300)
    mid_y = 0.5 * (np.interp(xs, ox, oy) + np.interp(xs, ix, iy))
    a, b, c = np.polyfit(xs, mid_y, 2)
    a = max(float(a), 1e-6)

    def arm(x0: float, direction: int, count: int) -> np.ndarray:
        span = count * spacing * 1.15
        u = np.linspace(x0, x0 + direction * span, 6000)
        y = a * u**2 + b * u + c
        curve = LineString(np.column_stack((u, y)))
        pts = np.array([curve.interpolate(i * spacing).coords[0] for i in range(1, count + 1)])
        return pts[::-1] if direction < 0 else pts

    mid_x = np.arange(mid_count + 1, dtype=float) * spacing
    mid_pts = np.column_stack((mid_x, a * mid_x**2 + b * mid_x + c))
    return np.vstack([arm(0.0, -1, south_nodes), mid_pts, arm(SECTION_M, +1, north_nodes)])


def course(cfg: dict, *, tension: str | None = None) -> dict:
    """Evenly spaced nodes on the mapped main route, in the pilot reach's local axes."""
    plan = json.loads(CONFIG.read_text())
    if tension is not None:
        profiles = plan.get("tension_profiles", {})
        if tension not in profiles:
            raise ValueError(
                f"Unknown tension profile {tension!r}; expected one of {sorted(profiles)}"
            )
        plan.update(profiles[tension])
        plan["tension_profile"] = tension
    else:
        plan.setdefault("tension_profile", "optimized")
    marks = read_marks()
    include_south = bool(plan.get("include_south_section", False))
    line = barrier_line(marks, include_south_section=include_south)
    frame = reach(cfg["spacing_m"])
    spacing = plan["node_spacing_m"]
    bearing = math.radians(frame["grid_bearing_deg"])
    axes = np.array(
        [[math.sin(bearing), math.cos(bearing)], [-math.cos(bearing), math.sin(bearing)]]
    )
    if include_south:
        origin_chainage = line.project(Point(*frame["origin_utm16n_m"]))
        south_nodes = int(math.floor(origin_chainage / spacing))
        north_nodes = int(math.floor((line.length - origin_chainage) / spacing))
        chainage = origin_chainage + spacing * np.arange(-south_nodes, north_nodes + 1)
    else:
        half = int(line.length / 2 // spacing)
        chainage = line.length / 2 + spacing * np.arange(-half, half + 1)
    utm = np.array([line.interpolate(c).coords[0] for c in chainage])
    rest = (utm - frame["origin_utm16n_m"]) @ axes.T
    if include_south and plan.get("smooth_convex"):
        mid_count = round(SECTION_M / spacing)
        north_nodes = len(rest) - 1 - south_nodes - mid_count
        if (
            plan.get("center_between_anchors")
            and plan.get("use_mapped_anchors")
            and not plan.get("moorings")
        ):
            work = _anchor_centerline(
                marks,
                line,
                np.asarray(frame["origin_utm16n_m"]),
                axes,
                (float(rest[0, 0]), float(rest[-1, 0])),
                south_nodes,
                mid_count,
                north_nodes,
                spacing,
                set(plan.get("exclude_anchor_labels", [])),
            )
            target_surge = float(plan.get("target_surge_m", 6.0))
            rest = np.column_stack((work[:, 0], work[:, 1] - target_surge))
        else:
            south_pts = _smooth_convex_arm(float(rest[0, 1]), south_nodes * spacing, spacing, -1)
            mid_pts = np.column_stack(
                (np.arange(mid_count + 1, dtype=float) * spacing, np.zeros(mid_count + 1))
            )
            north_pts = _smooth_convex_arm(float(rest[-1, 1]), north_nodes * spacing, spacing, +1)
            rest = np.vstack([south_pts, mid_pts, north_pts])
        chainage = np.arange(len(rest), dtype=float) * spacing
        utm = frame["origin_utm16n_m"] + rest @ axes
        line = LineString(utm)
    tangent = np.gradient(rest, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    normal = np.column_stack((-tangent[:, 1], tangent[:, 0]))
    bed = Bed()
    depth = np.array([survey_depth(bed, x, y) or bed.depth(x, y) or math.nan for x, y in utm])
    sounding = sounded_depth(frame, utm)
    depth = np.where(np.isfinite(sounding), sounding, depth)
    if not np.isfinite(depth).all():
        raise ValueError("Missing water depths on the mapped route")
    return {
        "plan": plan,
        "marks": marks,
        "line": line,
        "frame": frame,
        "axes": axes,
        "chainage": chainage,
        "utm": utm,
        "rest": rest,
        "normal": normal,
        "depth": depth,
        "bed": bed,
    }


def sounded_depth(frame: dict, utm: np.ndarray) -> np.ndarray:
    """Depths between the 2025 echo-sounded contours, NaN beyond them."""
    local = Frame(tuple(frame["origin_utm16n_m"]), frame["grid_bearing_deg"])
    return np.round(-sounded(local, *local.local(utm[:, 0], utm[:, 1])), 3)


def survey_depth(bed: Bed, east: float, north: float) -> float | None:
    """Interpolate between pixel centres. A gap in any of the four leaves the depth unknown."""
    a = bed.transform
    col, row = (east - a.c) / a.a - 0.5, (north - a.f) / a.e - 0.5
    c, r = math.floor(col), math.floor(row)
    rows, cols = bed.z.shape
    if not (0 <= c < cols - 1 and 0 <= r < rows - 1):
        return None
    u, v = col - c, row - r
    block = bed.z[r : r + 2, c : c + 2]
    value = (1 - v) * ((1 - u) * block[0, 0] + u * block[0, 1]) + v * (
        (1 - u) * block[1, 0] + u * block[1, 1]
    )
    return round(-float(value), 3) if math.isfinite(value) else None


def _mapped_legs(cfg: dict, path: dict) -> list[dict]:
    """Place anchors from the HMB Barrier Anchors layer onto 25 m section joints.

    Chain length stays fixed and each rope length is sized for one uniform surge target so the
    barrier stays aligned along its slightly offshore-convex mapped curve.
    """
    plan, chainage, rest, line = path["plan"], path["chainage"], path["rest"], path["line"]
    spacing = plan["node_spacing_m"]
    section_step = round(plan.get("section_spacing_m", cfg["spacing_m"]) / spacing)
    joints = list(range(0, len(chainage), section_step))
    excluded = set(plan.get("exclude_anchor_labels", []))
    candidates = [
        m
        for m in path["marks"]
        if m.layer == MAIN and m.is_point and m.role == "candidate" and m.label not in excluded
    ]
    origin = np.asarray(path["frame"]["origin_utm16n_m"])
    axes = path["axes"]
    offshore: list[tuple[float, float, float, float, float, str]] = []
    inshore: list[tuple[float, float, float, float, float, str]] = []
    for mark in candidates:
        east, north = mark.xy[0]
        ax, ay = (np.array([east, north]) - origin) @ axes.T
        ch = line.project(Point(east, north))
        foot = np.array(line.interpolate(ch).coords[0])
        _, fy = (foot - origin) @ axes.T
        item = (float(ax), float(ay), float(east), float(north), float(ch), mark.label)
        (inshore if ay > fy else offshore).append(item)
    offshore.sort()
    inshore.sort()
    if len(offshore) != len(joints):
        raise ValueError(
            f"Expected {len(joints)} offshore anchors for {len(joints)} section joints, "
            f"found {len(offshore)}"
        )
    assigned: list[tuple[str, int, tuple[float, float, float, float, float, str]]] = [
        ("offshore", joint, item) for joint, item in zip(joints, offshore, strict=True)
    ]
    used_inshore: set[int] = set()
    for item in inshore:
        ch = item[4]
        joint = min(
            (j for j in joints if j not in used_inshore), key=lambda j: abs(chainage[j] - ch)
        )
        used_inshore.add(joint)
        assigned.append(("inshore", joint, item))

    legs: list[dict] = []
    for side, node, (ax, ay, east, north, _, label) in assigned:
        sign = 1.0 if side == "inshore" else -1.0
        raster = survey_depth(path["bed"], east, north) or path["bed"].depth(east, north)
        px, py = rest[node]
        legs.append(
            {
                "id": label,
                "node": node,
                "side": side,
                "sign": sign,
                "chainage_m": round(float(chainage[node]), 3),
                "offset_m": round(math.hypot(px - ax, py - ay), 3),
                "chain_m": float(cfg["chain_m"]),
                "anchor": np.array([ax, ay]),
                "anchor_utm16n_m": [round(east, 3), round(north, 3)],
                "depth_m": float(raster) if raster is not None else float(path["depth"][node]),
                "depth_source": "satellite at anchor" if raster is not None else "depth at post",
            }
        )
    sounding = sounded_depth(path["frame"], np.array([leg["anchor_utm16n_m"] for leg in legs]))
    for leg, depth in zip(legs, sounding, strict=True):
        if math.isfinite(depth):
            leg.update(depth_m=float(depth), depth_source="2025 echo sounding at anchor")

    target_surge = float(plan.get("target_surge_m", 6.0))
    pretension = float(plan.get("longitudinal_pretension_N", 0.0))
    reach_m, eye_z = lower_eye(cfg)
    ea_rope = float(cfg["rope"]["ea_N"])
    end_nodes = (0, len(rest) - 1)
    by_node: dict[int, dict[str, dict]] = {}
    for leg in legs:
        by_node.setdefault(leg["node"], {})[leg["side"]] = leg
    end_tensions: dict[str, float] = {}
    for node in end_nodes:
        pair = by_node.get(node, {})
        if "offshore" in pair and "inshore" in pair:
            post = rest[node] + np.array([0.0, target_surge])
            span = rest[1] - rest[0] if node == 0 else rest[-2] - rest[-1]
            t_in = span / np.linalg.norm(span)
            lo, li = pair["offshore"], pair["inshore"]
            ho, hi = lo["anchor"] - post, li["anchor"] - post
            eo = post + reach_m * ho / np.linalg.norm(ho)
            ei = post + reach_m * hi / np.linalg.norm(hi)
            vo = np.array(
                [lo["anchor"][0] - eo[0], lo["anchor"][1] - eo[1], -lo["depth_m"] - eye_z]
            )
            vi = np.array(
                [li["anchor"][0] - ei[0], li["anchor"][1] - ei[1], -li["depth_m"] - eye_z]
            )
            uo, ui = vo / np.linalg.norm(vo), vi / np.linalg.norm(vi)
            rhs = -(pretension * t_in + np.array([0.0, 8000.0]))
            t_o, t_i = np.linalg.solve(np.column_stack([uo[:2], ui[:2]]), rhs)
            if t_o > 0 and t_i > 0:
                end_tensions[lo["id"]] = float(t_o)
                end_tensions[li["id"]] = float(t_i)

    centered = bool(plan.get("center_between_anchors"))
    inshore_pretension = float(plan.get("inshore_pretension_N", 5000.0))
    inshore_fy_by_node: dict[int, float] = {}
    ordered = sorted(legs, key=lambda leg: leg["side"] != "inshore")
    for leg in ordered:
        px, py = rest[leg["node"]]
        ax, ay = leg["anchor"]
        sign = leg["sign"]
        is_end_v = leg["id"] in end_tensions
        surge = (
            target_surge if (leg["side"] == "offshore" or is_end_v or centered) else -target_surge
        )
        post_w = np.array([px, py + surge])
        hvec = leg["anchor"] - post_w
        hdist = float(np.linalg.norm(hvec))
        eye_w = post_w + (
            reach_m * hvec / hdist if hdist > 1e-6 else np.array([0.0, sign * reach_m])
        )
        slant = math.hypot(math.hypot(eye_w[0] - ax, eye_w[1] - ay), leg["depth_m"] + eye_z)
        rope = slant - leg["chain_m"]
        if is_end_v:
            rope -= end_tensions[leg["id"]] * rope / ea_rope
        elif leg["side"] == "inshore" and centered:
            # Keep every interior inshore line taut enough to lift the rope cleanly off the seabed.
            rope -= inshore_pretension * rope / ea_rope
            inshore_fy_by_node[leg["node"]] = (
                inshore_pretension * abs(eye_w[1] - ay) / max(slant, 1.0)
            )
        elif leg["side"] == "offshore":
            # Compensate elastic rope stretch at nominal working drag + opposing inshore pretension.
            dy = abs(eye_w[1] - ay)
            fy = 16000.0 + inshore_fy_by_node.get(leg["node"], 0.0)
            t_est = fy * slant / max(dy, 1.0)
            rope -= t_est * rope / ea_rope
        rope = round(rope, 2)
        if rope <= 0:
            raise ValueError(f"Anchor {leg['id']} is too close to fit a {leg['chain_m']} m chain")
        leg["rope_m"] = rope
    legs.sort(key=lambda leg: (leg["side"] != "offshore", leg["node"]))
    if len({leg["id"] for leg in legs}) != len(legs):
        raise ValueError("Mooring IDs must be unique")
    return legs


def layout(cfg: dict, path: dict) -> list[dict]:
    """Place mapped anchors or the pilot's leg pattern unless the plan lists the legs itself."""
    plan, chainage = path["plan"], path["chainage"]
    spacing = plan["node_spacing_m"]
    middle = len(chainage) // 2
    rows = plan.get("moorings")
    if not rows and plan.get("use_mapped_anchors"):
        return _mapped_legs(cfg, path)
    if not rows:
        rows = []
        for side, key in (("offshore", "offshore_spacing_m"), ("inshore", "inshore_spacing_m")):
            step = round(plan[key] / spacing)
            reach_nodes = (middle - round(plan["end_margin_m"] / spacing)) // step
            for j in range(-reach_nodes, reach_nodes + 1):
                rows.append({"side": side, "chainage_m": float(chainage[middle + j * step])})
    legs: list[dict] = []
    for row in rows:
        node = round((row["chainage_m"] - chainage[0]) / spacing)
        if not 0 <= node < len(chainage) or row["side"] not in ("offshore", "inshore"):
            raise ValueError(f"Mooring outside the route or with an unknown side: {row}")
        sign = 1.0 if row["side"] == "inshore" else -1.0
        offset = row.get("offset_m", cfg["horizontal_offset_m"])
        anchor = path["rest"][node] + sign * offset * path["normal"][node]
        east, north = path["frame"]["origin_utm16n_m"] + anchor @ path["axes"]
        raster = survey_depth(path["bed"], east, north)
        legs.append(
            {
                "id": row.get("id"),
                "node": node,
                "side": row["side"],
                "sign": sign,
                "chainage_m": round(float(chainage[node]), 3),
                "offset_m": offset,
                "rope_m": row.get("rope_m", cfg["rope_m"]),
                "chain_m": row.get("chain_m", cfg["chain_m"]),
                "anchor": anchor,
                "anchor_utm16n_m": [round(float(east), 3), round(float(north), 3)],
                "depth_m": raster if raster is not None else float(path["depth"][node]),
                "depth_source": "satellite at anchor" if raster is not None else "depth at post",
            }
        )
    sounding = sounded_depth(path["frame"], np.array([leg["anchor_utm16n_m"] for leg in legs]))
    for leg, depth in zip(legs, sounding, strict=True):
        if math.isfinite(depth):
            leg.update(depth_m=float(depth), depth_source="2025 echo sounding at anchor")
    legs.sort(key=lambda leg: (leg["side"] != "offshore", leg["node"]))
    counts = {"offshore": 0, "inshore": 0}
    for leg in legs:
        counts[leg["side"]] += 1
        leg["id"] = leg["id"] or f"{leg['side'][0].upper()}{counts[leg['side']]:02d}"
    if len({leg["id"] for leg in legs}) != len(legs):
        raise ValueError("Mooring IDs must be unique")
    return legs


def lower_eye(cfg: dict) -> tuple[float, float]:
    """Offset from the post and height of the lower eye with both ties at natural length."""
    rig = cfg["bridle"]
    rise = (
        cfg["freeboard_m"] + cfg["draft_m"] - rig["eye_above_center_m"] - rig["eye_below_center_m"]
    ) / 2
    return math.sqrt(rig["length_m"] ** 2 - rise**2), rise - cfg["draft_m"]


def deck(
    cfg: dict, path: dict, legs: list[dict], floor: float, max_step: float, eyes: np.ndarray
) -> str:
    rope, chain = cfg["rope"], cfg["chain"]
    rows = [
        "--------------------------- MoorDyn v2 -----------------------------------",
        "Akumal mapped route. Assumed leg positions and generic properties.",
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
    count = len(legs)
    for i, leg in enumerate(legs, 1):
        x, y = leg["anchor"]
        rows.append(f"{i} Fixed {x:.4f} {y:.4f} {-floor} 0 0 0 0")
    for i, leg in enumerate(legs, 1):
        ax, ay = leg["anchor"]
        ex, ey = eyes[i - 1, 0], eyes[i - 1, 1]
        dx, dy = ex - ax, ey - ay
        dist = math.hypot(dx, dy)
        step = min(0.99 * leg["chain_m"], 0.5 * dist)
        x = ax + (step * dx / dist if dist else 0.0)
        y = ay + (step * dy / dist if dist else 0.0)
        rows.append(f"{count + i} Free {x:.4f} {y:.4f} {-floor} {cfg['junction_mass_kg']} 0 0.01 0")
    for i, leg in enumerate(legs, 1):
        ex, ey, ez = eyes[i - 1]
        z = ez - (floor - leg["depth_m"])
        rows.append(f"{2 * count + i} Coupled {ex:.4f} {ey:.4f} {z:.4f} 0 0 0 0")
    rows.extend(
        [
            "--------------------------- LINES ----------------------------------------",
            "ID LineType AttachA AttachB UnstrLen NumSegs LineOutputs",
            "(-) (-) (-) (-) (m) (-) (-)",
        ]
    )
    for i, leg in enumerate(legs, 1):
        rows.append(f"{2 * i - 1} chain {i} {count + i} {leg['chain_m']} {chain['elements']} -")
        rows.append(
            f"{2 * i} rope {count + i} {2 * count + i} {leg['rope_m']} {rope['elements']} -"
        )
    rows.extend(
        [
            "--------------------------- OPTIONS --------------------------------------",
            "0 writeLog",
            f"{max_step:.17g} dtM",
            f"{floor} WtrDpth",
            f"{cfg['seawater_kg_m3']} WtrDnsty",
            f"{cfg['g_m_s2']} g",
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


class Legs(Moorings):
    """Any number of two-part legs, each on a flat bed at its own anchor depth."""

    def __init__(self, directory: Path, text: str, legs: list[dict], floor: float, eyes):
        self.ids = [leg["id"] for leg in legs]
        self.drop = np.array([floor - leg["depth_m"] for leg in legs])
        source = directory / "lines.txt"
        source.write_text(text)
        self.system = moordyn.Create(str(source))
        if not self.system:
            raise RuntimeError("MoorDyn could not load the moorings")
        try:
            moordyn.SetLogLevel(self.system, 1)
            x = self.lowered(eyes).ravel().tolist()
            if moordyn.NCoupledDOF(self.system) != len(x):
                raise ValueError("Expected one coupled buoy eye for each leg")
            if moordyn.Init(self.system, x, [0.0] * len(x)) != 0:
                raise RuntimeError("MoorDyn initialisation failed")
            self.lines = [
                (moordyn.GetLine(self.system, 2 * i + 1), moordyn.GetLine(self.system, 2 * i + 2))
                for i in range(len(legs))
            ]
        except BaseException:
            self.close()
            raise

    def lowered(self, positions: np.ndarray) -> np.ndarray:
        return positions - np.column_stack((np.zeros((len(self.drop), 2)), self.drop))

    def step(
        self, positions: np.ndarray, velocities: np.ndarray, time: float, step: float
    ) -> np.ndarray:
        values = moordyn.Step(
            self.system,
            self.lowered(positions).ravel().tolist(),
            velocities.ravel().tolist(),
            time,
            step,
        )
        return np.asarray(values).reshape((len(self.ids), 3))

    def snapshot(self) -> list[dict]:
        output = []
        for name, drop, (chain, rope) in zip(self.ids, self.drop, self.lines, strict=True):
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
                    "nodes": np.round(np.asarray(coords) + [0, 0, drop], 3).tolist(),
                    "tension_N": round(math.hypot(*at_top), 1),
                    "anchor_N": round(math.hypot(*at_anchor), 1),
                    "anchor_horizontal_N": round(math.hypot(*at_anchor[:2]), 1),
                    "anchor_vertical_N": round(at_anchor[2], 1),
                    "top_vertical_N": round(-at_top[2], 1),
                }
            )
        return output


class Buoys(Bridles):
    """3D upright mooring buoys and two-branch bridles aligned along each leg's true 3D pull."""

    def __init__(
        self,
        cfg: dict,
        station: np.ndarray,
        side: np.ndarray,
        offset_xy: np.ndarray,
        z: float,
    ):
        self.cfg = cfg["bridle"]
        self.rho = cfg["seawater_kg_m3"]
        self.g = cfg["g_m_s2"]
        self.side = side
        self.station = station
        self.eye = np.column_stack((offset_xy[:, 0], offset_xy[:, 1], np.full(len(side), z)))
        self.velocity = np.zeros_like(self.eye)
        self.attached_z = np.array([cfg["freeboard_m"], -cfg["draft_m"]])
        self.span = self.cfg["eye_above_center_m"] + self.cfg["eye_below_center_m"]
        self.post_relative_to_eye = self.attached_z - np.array([self.span, 0.0])
        self.tension = np.zeros((len(side), 2))
        self.force = np.zeros_like(self.eye)
        self.contact = np.zeros(len(side))

    def pull(self, y: np.ndarray, z: np.ndarray, v: np.ndarray, vz: np.ndarray) -> np.ndarray:
        """Return the 3D force each buoy applies to its post through the two ties and any contact."""
        c = self.cfg
        dx = self.eye[:, 0]
        dy = self.eye[:, 1] - y[self.station]
        dz = self.eye[:, 2, None] - z[self.station, None] - self.post_relative_to_eye
        dvx = self.velocity[:, 0]
        dvy = self.velocity[:, 1] - v[self.station]
        dvz = self.velocity[:, 2] - vz[self.station]
        length = np.sqrt(dx[:, None] ** 2 + dy[:, None] ** 2 + dz**2)
        rate = ((dx * dvx + dy * dvy)[:, None] + dz * dvz[:, None]) / length
        stretch = length - c["length_m"]
        self.tension = np.where(
            stretch > 0,
            np.maximum(0.0, c["ea_N"] * stretch / c["length_m"] + c["damping_Ns_m"] * rate),
            0.0,
        )
        per_m = self.tension / length
        r_h = np.hypot(dx, dy)
        rx = np.where(r_h > 1e-6, dx / r_h, 0.0)
        ry = np.where(r_h > 1e-6, dy / r_h, self.side)
        penetration = c["post_clearance_m"] - r_h
        v_radial = rx * dvx + ry * dvy
        self.contact = np.where(
            penetration > 0,
            np.maximum(
                0.0,
                c["contact_stiffness_N_m"] * penetration - c["contact_damping_Ns_m"] * v_radial,
            ),
            0.0,
        )
        self.force[:, 0] = dx * per_m.sum(axis=1) - rx * self.contact
        self.force[:, 1] = dy * per_m.sum(axis=1) - ry * self.contact
        self.force[:, 2] = (dz * per_m).sum(axis=1)
        return self.force

    def advance(
        self,
        mooring: np.ndarray,
        surface: np.ndarray,
        water_speed: np.ndarray,
        vertical_speed: np.ndarray,
        dt: float,
    ) -> np.ndarray:
        """Kick then drift each upright buoy in 3D under MoorDyn, bridle, buoyancy and drag."""
        c = self.cfg
        self.immersion = immersed_fraction(
            surface - self.eye[:, 2] - c["eye_below_center_m"], c["float_height_m"]
        )
        delta_x = -self.velocity[:, 0]
        delta_y = water_speed - self.velocity[:, 1]
        delta_z = vertical_speed - self.velocity[:, 2]
        area = c["float_diameter_m"] * 2 * c["float_height_m"]
        drag = (
            0.5
            * self.rho
            * c["cd"]
            * area
            * self.immersion
            * np.sqrt(delta_x**2 + delta_y**2 + delta_z**2)
        )
        lift = self.g * (self.rho * c["float_volume_m3"] * self.immersion - c["dry_mass_kg"])
        scale = dt / (c["dry_mass_kg"] + c["added_mass_kg"])
        self.velocity[:, 0] += scale * (mooring[:, 0] - self.force[:, 0] + drag * delta_x)
        self.velocity[:, 1] += scale * (mooring[:, 1] - self.force[:, 1] + drag * delta_y)
        self.velocity[:, 2] += scale * (mooring[:, 2] - self.force[:, 2] + drag * delta_z + lift)
        return self.eye + dt * self.velocity


def chords(
    place: np.ndarray,
    speed: np.ndarray,
    rest: np.ndarray,
    net: dict,
    pretension_N: float = 0.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Elastic, tension-only chords with axial dashpots and optional longitudinal pretension."""
    span = np.diff(place, axis=0)
    length = np.linalg.norm(span, axis=1)
    rate = (span * np.diff(speed, axis=0)).sum(axis=1) / length
    tension = np.maximum(
        0.0,
        pretension_N + (net["combined_ea_N"] * (length - rest) + net["damping_Ns"] * rate) / rest,
    )
    pull = (tension / length)[:, None] * span
    force = np.zeros_like(place)
    force[:-1] += pull
    force[1:] -= pull
    return force, tension


def simulate(
    cfg: dict,
    *,
    warmup: int = 80,
    substeps: int = 10,
    duration: int = DURATION,
    max_line_step: float = 0.00026,
    tension: str | None = None,
) -> dict:
    """Advance every post along the pilot's shoreward axis. Posts do not slide along the route.

    A common direction keeps the kinks of the mapped line from stretching the net as it surges.
    """
    if "heave" in cfg:
        raise ValueError("The route model prescribes post heights at the passing surface")
    hz = FPS * substeps
    dt = 1 / hz
    line_steps = math.ceil(dt / max_line_step)
    max_line_step = dt / line_steps
    path = course(cfg, tension=tension)
    legs = layout(cfg, path)
    rest, normal, depth = path["rest"], path["normal"], path["depth"]
    count = len(rest)
    station = np.array([leg["node"] for leg in legs])
    sign = np.array([leg["sign"] for leg in legs])
    leg_depth = np.array([leg["depth_m"] for leg in legs])
    median = float(np.median(depth))
    wave = wave_parameters(cfg["height_m"], cfg["period_s"], median, cfg["g_m_s2"])
    k, omega = wave["k_rad_m"], wave["omega_rad_s"]
    draft = cfg["draft_m"]

    def kinematics(local_depth: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        amplitude = np.minimum(wave["amplitude_m"], 0.39 * local_depth)
        orbital = (
            amplitude * omega * np.cosh(k * (local_depth - draft / 2)) / np.sinh(k * local_depth)
        )
        return amplitude, orbital

    amplitude, orbital = (np.concatenate(v) for v in zip(kinematics(depth), kinematics(leg_depth)))
    # Current, wind and waves all travel along the shoreward axis. Cross-flow on an oblique screen.
    cross = normal[:, 1]
    span_rest = np.diff(rest, axis=0)
    chord_rest = np.linalg.norm(span_rest, axis=1)
    pretension = float(path["plan"].get("longitudinal_pretension_N", 0.0))
    end_ty_south = float(span_rest[0, 1] / chord_rest[0])
    end_ty_north = float(span_rest[-1, 1] / chord_rest[-1])
    width = np.zeros(count)
    width[:-1] += chord_rest / 2
    width[1:] += chord_rest / 2
    net = cfg["net"]
    inertia = width * net["inertia_kg_m"]
    fraction = cfg["blocked_fraction"]
    wet_area_cd = draft * ((1 - fraction) * net["clean_cd"] + fraction * net["blocked_cd"])
    dry_area_cd = cfg["freeboard_m"] * net["air_cd"]
    reach_m, height = lower_eye(cfg)
    mapped = bool(path["plan"].get("use_mapped_anchors") and not path["plan"].get("moorings"))
    start_q = float(path["plan"].get("target_surge_m", 0.0)) if mapped else 0.0
    end_pairs = {
        node
        for node in (0, count - 1)
        if {leg["side"] for leg in legs if leg["node"] == node} == {"offshore", "inshore"}
    }
    offset_xy = np.zeros((len(legs), 2))
    for i, leg in enumerate(legs):
        post_start = rest[leg["node"]] + np.array([0.0, start_q])
        hvec = leg["anchor"] - post_start
        hdist = float(np.linalg.norm(hvec))
        dir_xy = hvec / hdist if hdist > 1e-6 else np.array([0.0, leg["sign"]])
        offset_xy[i] = np.array([0.0, start_q]) + reach_m * dir_xy
    rig = Buoys(cfg, station, sign, offset_xy, height)

    def eyes(local: np.ndarray) -> np.ndarray:
        return np.column_stack(
            (rest[station, 0] + local[:, 0], rest[station, 1] + local[:, 1], local[:, 2])
        )

    floor = float(max(depth.max(), leg_depth.max()) + BED_MARGIN_M)
    q = np.full(count, start_q)
    v, z, vz = (np.zeros(count) for _ in range(3))
    mooring_loads = np.zeros((len(legs), 3))
    buoy_surface = np.zeros(len(legs))
    buoy_vertical = np.zeros(len(legs))
    speed = np.zeros(count + len(legs))
    frames = []
    peak = {
        key: np.zeros(len(legs))
        for key in ("tension_N", "anchor_N", "bridle_upper_N", "bridle_lower_N", "net_axial_N")
    }
    peak_axial = 0.0
    ramp_time = max(1, min(20, warmup))
    init_eyes = eyes(rig.eye)
    with (
        TemporaryDirectory(prefix="barrier-") as directory,
        closing(
            Legs(
                Path(directory),
                deck(cfg, path, legs, floor, max_line_step, init_eyes),
                legs,
                floor,
                init_eyes,
            )
        ) as moorings,
    ):
        for n in range(-warmup * hz, duration * hz + 1):
            time = n / hz
            elapsed = time + warmup
            ramp = 0.5 - 0.5 * math.cos(math.pi * min(1.0, elapsed / ramp_time))
            reactions = rig.pull(q, z, v, vz)
            water = ramp * (cfg["current_mps"] + speed[:count])
            drag = screen_drag((water - v) * cross, width, wet_area_cd, cfg["seawater_kg_m3"])
            drag += screen_drag(
                (ramp * cfg["wind_mps"] - v) * cross, width, dry_area_cd, cfg["air_kg_m3"]
            )
            drag *= cross
            place = np.column_stack((rest[:, 0], rest[:, 1] + q, z))
            coupling, axial = chords(
                place,
                np.column_stack((np.zeros(count), v, vz)),
                chord_rest,
                net,
                pretension_N=ramp * pretension,
            )
            if pretension:
                # When an end lacks a V-pair, balance the lateral component of longitudinal tension.
                if 0 not in end_pairs:
                    coupling[0, 1] -= ramp * pretension * end_ty_south
                if (count - 1) not in end_pairs:
                    coupling[-1, 1] += ramp * pretension * end_ty_north
            leg_axial = np.maximum(
                axial[np.maximum(station - 1, 0)],
                axial[np.minimum(station, len(axial) - 1)],
            )
            if n >= 0:
                peak_axial = max(peak_axial, float(axial.max()))
                peak["tension_N"] = np.maximum(peak["tension_N"], moorings.top_tensions())
                peak["anchor_N"] = np.maximum(
                    peak["anchor_N"], [math.hypot(h, u) for h, u in moorings.anchor_components()]
                )
                peak["net_axial_N"] = np.maximum(peak["net_axial_N"], leg_axial)
                for j, key in enumerate(("bridle_upper_N", "bridle_lower_N")):
                    peak[key] = np.maximum(peak[key], rig.tension[:, j])
            if n >= 0 and n % substeps == 0:
                boom = place.round(3)
                lines = moorings.snapshot()
                annotate(rig, cfg, lines, boom, buoy_surface, leg_axial)
                frames.append(
                    {
                        "t_s": round(time, 6),
                        "boom": boom.tolist(),
                        "lines": lines,
                        "screen_force_N": round(float(drag.sum()), 1),
                        "max_net_axial_N": round(float(axial.max()), 1),
                        "max_surge_m": round(float(np.abs(q).max()), 3),
                    }
                )
            if n == duration * hz:
                break
            force = drag + coupling[:, 1]
            np.add.at(force, station, reactions[:, 1])
            v += dt * force / inertia
            q += dt * v
            ramp_next = 0.5 - 0.5 * math.cos(math.pi * min(1.0, (elapsed + dt) / ramp_time))
            next_eye = rig.advance(
                mooring_loads,
                buoy_surface,
                ramp * (cfg["current_mps"] + speed[count:]),
                buoy_vertical,
                dt,
            )
            shoreward = np.concatenate((rest[:, 1] + q, rest[station, 1] + next_eye[:, 1]))
            phase = np.cos(k * shoreward - omega * (time + dt))
            speed = orbital * phase
            surface = ramp_next * amplitude * phase
            vz = (surface[:count] - z) / dt
            z = surface[:count]
            buoy_vertical = (surface[count:] - buoy_surface) / dt
            buoy_surface = surface[count:]
            if (
                not np.isfinite(next_eye).all()
                or np.max(np.abs(v)) > 50
                or np.max(np.abs(rig.velocity)) > 50
            ):
                raise ArithmeticError(f"Integration unstable at t = {time} s")
            mooring_loads = moorings.step(eyes(rig.eye), rig.velocity, elapsed, dt)
            rig.eye = next_eye
    for i, leg in enumerate(legs):
        leg.update({key: round(float(values[i]), 1) for key, values in peak.items()})
        leg["anchor_local_m"] = leg.pop("anchor").round(3).tolist()
        del leg["sign"]
    return {
        "case": cfg["case"],
        "title": cfg["title"],
        "fps": FPS,
        "depth_m": median,
        "wave": wave,
        "current_mps": cfg["current_mps"],
        "wind_mps": cfg["wind_mps"],
        "blocked_fraction": fraction,
        "reach": path["frame"],
        "route": {
            "description": path["plan"]["description"],
            "mapped_anchors": bool(
                path["plan"].get("use_mapped_anchors") and not path["plan"].get("moorings")
            ),
            "target_surge_m": path["plan"].get("target_surge_m")
            if path["plan"].get("use_mapped_anchors") and not path["plan"].get("moorings")
            else None,
            "tension_profile": path["plan"].get("tension_profile", "optimized"),
            "longitudinal_pretension_N": pretension,
            "inshore_pretension_N": float(path["plan"].get("inshore_pretension_N", 0.0)),
            "length_m": round(float(path["chainage"][-1] - path["chainage"][0]), 3),
            "node_spacing_m": path["plan"]["node_spacing_m"],
            "first_chainage_m": round(float(path["chainage"][0]), 3),
            "depth_m": depth.tolist(),
            "legs": legs,
            "peak_net_axial_N": round(peak_axial, 1),
        },
        "assumptions": cfg,
        "numerics": {
            "warmup_s": warmup,
            "ramp_s": ramp_time,
            "screen_dt_s": dt,
            "max_moordyn_dt_s": max_line_step,
            "moordyn_bed_m": floor,
        },
        "frames": frames,
    }


def annotate(
    rig: Buoys,
    cfg: dict,
    lines: list[dict],
    boom: np.ndarray,
    surface: np.ndarray,
    leg_axial: np.ndarray | None = None,
):
    c = cfg["bridle"]
    immersion = immersed_fraction(
        surface - rig.eye[:, 2] - c["eye_below_center_m"], c["float_height_m"]
    )
    for i, line in enumerate(lines):
        eye = line["nodes"][-1]
        if abs(rig.eye[i, 2] - eye[2]) > 0.00051:
            raise ValueError("Mooring endpoint and buoy eye diverged")
        x, y, z = boom[rig.station[i]]
        line["buoy_center"] = [*eye[:2], round(eye[2] + c["eye_below_center_m"], 3)]
        line["immersed_fraction"] = round(float(immersion[i]), 4)
        line["buoy_surface_z_m"] = round(float(surface[i]), 4)
        line["contact_N"] = round(float(rig.contact[i]), 1)
        if leg_axial is not None:
            line["net_axial_N"] = round(float(leg_axial[i]), 1)
        for j, key in enumerate(("bridle_upper", "bridle_lower")):
            post = [float(x), float(y), round(float(z + rig.attached_z[j]), 3)]
            fitting = [*eye[:2], round(eye[2] + rig.span, 3)] if j == 0 else eye
            line[key] = [post, fitting]
            line[key + "_N"] = round(float(rig.tension[i, j]), 1)


def section(result: dict, first: int | None = None) -> dict:
    """Package the full barrier with its 100 m Blender-rigged stretch and all monitored moorings.

    Every leg stays fully inspectable in ``frame['lines']`` with no 100 m monitoring restriction.
    """
    plan = result["route"]
    nodes = round(SECTION_M / plan["node_spacing_m"])
    boom0 = np.array(result["frames"][0]["boom"])
    if first is None:
        first = int(np.argmin(np.abs(boom0[:, 0])))
    wanted = [(first + nodes * j // 4, "offshore") for j in range(5)]
    wanted.append((first + nodes // 2, "inshore"))
    index = {(leg["node"], leg["side"]): i for i, leg in enumerate(plan["legs"])}
    pilot_layout = not plan.get("mapped_anchors") and all(key in index for key in wanted)
    if pilot_layout:
        chosen = [index[key] for key in wanted]
        names = ("O1", "O2", "O3", "O4", "O5", "I1")
        others = [i for i in range(len(plan["legs"])) if i not in chosen]
    else:
        chosen = list(range(len(plan["legs"])))
        names = tuple(leg["id"] for leg in plan["legs"])
        others = []
    stations = np.arange(nodes + 1) * plan["node_spacing_m"]
    frames = []
    for frame in result["frames"]:
        boom = np.array(frame["boom"])
        cut = boom[first : first + nodes + 1].copy()
        if np.abs(cut[:, 0] - stations).max() > 0.005:
            raise ValueError("This stretch is not aligned with the viewer's stations")
        cut[:, 0] = stations
        boom_out = boom.copy()
        boom_out[first : first + nodes + 1, 0] = stations
        lines = []
        for i, name in zip(chosen, names, strict=True):
            leg = plan["legs"][i]
            line = {**frame["lines"][i], "id": name, "side": leg["side"]}
            if first <= leg["node"] <= first + nodes:
                at = float(stations[leg["node"] - first])
                for key in ("bridle_upper", "bridle_lower"):
                    post, fitting = line[key]
                    line[key] = [[at, *post[1:]], fitting]
            lines.append(line)
        frames.append(
            {
                **frame,
                "boom": cut.tolist(),
                "lines": lines,
                "route": {
                    "boom": boom_out.round(3).tolist(),
                    "lines": [
                        {
                            "nodes": np.round(frame["lines"][i]["nodes"][::3], 2).tolist(),
                            "buoy": frame["lines"][i]["buoy_center"],
                            "post": frame["lines"][i]["bridle_upper"][0],
                            "tension_N": frame["lines"][i]["tension_N"],
                        }
                        for i in others
                    ],
                },
            }
        )
    return {
        **result,
        "case": f"route-{result['case']}",
        "title": f"Whole barrier · {result['title']}",
        "route": {
            **plan,
            "section_first_node": first,
            "section_legs": [plan["legs"][i]["id"] for i in chosen],
            "other_legs": [plan["legs"][i]["id"] for i in others],
        },
        "frames": frames,
    }


def summary(result: dict) -> list[dict]:
    keys = (
        "id",
        "side",
        "chainage_m",
        "depth_m",
        "depth_source",
        "offset_m",
        "rope_m",
        "chain_m",
        "tension_N",
        "anchor_N",
        "bridle_upper_N",
        "bridle_lower_N",
        "net_axial_N",
    )
    rows = []
    for leg in result["route"]["legs"]:
        east, north = leg["anchor_utm16n_m"]
        rows.append(
            {**{key: leg[key] for key in keys}, "anchor_east_m": east, "anchor_north_m": north}
        )
    return rows


def run(
    name: str = "case1",
    destination: Path = DESTINATION,
    *,
    height_m: float | None = None,
    tension: str = "optimized",
    warmup: int = 80,
    duration: int = DURATION,
) -> Path:
    cfg = case_config(name)
    h = float(cfg["height_m"] if height_m is None else height_m)
    tag = int(round(h)) if math.isclose(h, round(h)) else h
    default_run = tension == "optimized" and math.isclose(h, cfg["height_m"])
    if default_run:
        stem = name
        cfg["title"] = f"{cfg['title']} · Optimized tension"
    else:
        prefix = f"{name}-{tension}" if tension != "optimized" else name
        stem = f"{prefix}-h{tag}"
        cfg["case"] = stem
        cfg["height_m"] = h
        label = "High tension" if tension == "high" else "Optimized tension"
        wave_text = f"{tag} m wave" if h > 0 else "0 m wave (flat water)"
        cfg["title"] = f"{label} · {wave_text}"
    result = simulate(cfg, warmup=warmup, duration=duration, tension=tension)
    destination.mkdir(parents=True, exist_ok=True)
    path = destination / f"{stem}.json"
    path.write_text(json.dumps(section(result), allow_nan=False, separators=(",", ":")) + "\n")
    rows = summary(result)
    with (destination / f"{stem}-legs.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", nargs="?", default="case1")
    parser.add_argument(
        "--tension",
        choices=("optimized", "high"),
        default="optimized",
        help="Tension profile from data/illustrative-route.json",
    )
    parser.add_argument(
        "--heights",
        type=float,
        nargs="+",
        help="Optional wave heights in metres (e.g. 0 1 3 4 5) using 60 s warmup and 5 s clips",
    )
    args = parser.parse_args()
    if args.heights:
        for height in args.heights:
            print(run(args.case, height_m=height, tension=args.tension, warmup=60, duration=5))
    else:
        print(run(args.case, tension=args.tension))


if __name__ == "__main__":
    main()
