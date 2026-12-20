"""Compose the 36-second bay, rig, waterline, line-force and record-length film."""

import argparse
import json
import math
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from html import escape
from pathlib import Path

import numpy as np

from .film import IRREGULAR, timeline
from .irregular import DETAIL
from .loads import envelopes, read_csv
from .longrun import DESTINATION
from .mooring import IDS
from .simulate import FPS

SITE = Path("build/film-site")
WORK = Path("build/combined")
REPORT = Path("reports/barrier.mp4")
INTRO, BODY, OUTRO = 6 * FPS, 20 * FPS, 4 * FPS
RIG = DETAIL * FPS
COUNT = INTRO + RIG + BODY + OUTRO
NAVY, DEEP, PANEL = "#061d30", "#041725", "#0d3043"
WHITE, MIST, RULE = "#f5fbfc", "#adcbd5", "#284d60"
MINT, BLUE, AMBER = "#61ebce", "#84cff4", "#ffb56c"


def text(x, y, label, size=26, color=WHITE, weight=500, *, align="start", spacing=0):
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
        f'letter-spacing="{spacing}" fill="{color}" text-anchor="{align}">'
        f"{escape(str(label))}</text>"
    )


def rect(x, y, width, height, color, opacity=1, radius=0):
    if width <= 0 or height <= 0:
        return ""
    return (
        f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="{radius}" '
        f'fill="{color}" opacity="{opacity}"/>'
    )


def line(x, y, ex, ey, color=RULE, width=1.5, more=""):
    return f'<path d="M{x} {y} L{ex} {ey}" fill="none" stroke="{color}" stroke-width="{width}" {more}/>'


def dot(x, y, radius, color, edge="none", stroke=0):
    return f'<circle cx="{x}" cy="{y}" r="{radius}" fill="{color}" stroke="{edge}" stroke-width="{stroke}"/>'


def points(xy):
    return " ".join(f"{x:.2f},{y:.2f}" for x, y in xy)


def path(xy, color, width=3, extra=""):
    if len(xy) < 2:
        return ""
    return f'<polyline points="{points(xy)}" stroke="{color}" stroke-width="{width}" fill="none" stroke-linejoin="round" stroke-linecap="round" {extra}/>'


def clock(s):
    ticks = round(s * 100)
    return f"{ticks // 6000:02}:{(ticks // 100) % 60:02}.{ticks % 100:02}"


def document(items):
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080" viewBox="0 0 1920 1080">'
        "<defs>"
        '<linearGradient id="orange" x1="0" y1="0" x2="0" y2="1">'
        '<stop stop-color="#ffd6a1"/><stop offset=".19" stop-color="#ff9761"/><stop offset=".60" stop-color="#ff572c"/><stop offset="1" stop-color="#bf301a"/></linearGradient>'
        '<linearGradient id="veil" x1="0" y1="0" x2="0" y2="1">'
        '<stop stop-color="#021729" stop-opacity=".78"/><stop offset="1" stop-color="#021729" stop-opacity="0"/></linearGradient>'
        '<linearGradient id="ocean" x1="0" y1="0" x2="0" y2="1">'
        '<stop stop-color="#127f99"/><stop offset="1" stop-color="#0a354e"/></linearGradient>'
        '<linearGradient id="fill" x1="0" y1="0" x2="0" y2="1">'
        f'<stop stop-color="{MINT}" stop-opacity=".42"/><stop offset="1" stop-color="{MINT}" stop-opacity=".03"/></linearGradient>'
        '<linearGradient id="shade"><stop stop-color="#041b30"/><stop offset=".62" stop-color="#041b30" stop-opacity=".91"/>'
        '<stop offset="1" stop-color="#041b30" stop-opacity="0"/></linearGradient>'
        '<pattern id="bed" patternUnits="userSpaceOnUse" width="15" height="15">'
        '<path d="M0,15L15,0" stroke="#416579" stroke-width="1.5"/></pattern>'
        '</defs><g font-family="Inter">' + "".join(items) + "</g></svg>"
    )


def opener(i: int, pixels_per_metre: float) -> list[str]:
    p = pixels_per_metre
    metres = max(n for n in (5, 10, 20, 25, 50, 100, 200) if n * p <= 230)
    x0 = 1830 - metres * p
    return [
        rect(0, 0, 865, 1080, "url(#shade)"),
        line(82, 104, 132, 104, MINT, 5),
        text(154, 113, "AKUMAL  /  MEXICO", 26, MINT, 600, spacing=3),
        text(78, 277, "Half Moon", 102, WHITE, 650, spacing=-4),
        text(78, 385, "Bay", 102, WHITE, 650, spacing=-4),
        text(83, 475, "Sargassum barrier", 52, WHITE, 550, spacing=-1),
        text(84, 535, "Wave motion and mooring loads", 31, MIST, 450),
        line(84, 610, 620, 610),
        line(87, 690, 148, 690, "#fff6cd", 8),
        dot(87, 690, 8, "#fff6cd"),
        dot(148, 690, 8, "#fff6cd"),
        text(180, 700, "100 m modelled section", 31, WHITE, 600),
        line(87, 762, 148, 762, "#ff9826", 7),
        text(180, 771, "Mapped route", 29),
        dot(117, 830, 8, WHITE),
        text(180, 839, "April 2026 surface GPS", 29),
        text(84, 960, "Seabed relief ×4", 24, MIST),
        text(84, 999, "CONABIO  /  ArrecifeSAM, 4 m grid", 23, MIST, 400),
        rect(x0 - 21, 921, 1870 - x0, 93, "#031828", 0.77, 9),
        text((x0 + 1830) / 2, 959, f"{metres} m", 25, WHITE, 600, align="middle"),
        line(x0, 987, 1830, 987, WHITE, 3),
        line(x0, 976, x0, 993, WHITE, 3),
        line(1830, 976, 1830, 993, WHITE, 3),
        rect(0, 1076, 1920 * (i + 1) / INTRO, 4, MINT),
    ]


def buoy_mark(x, z, width):
    result = []
    for index in [0, 1]:
        center = z + (0.5 - index) * width * 0.29
        result.append(
            f'<ellipse cx="{x:.2f}" cy="{center:.2f}" rx="{width * 0.5:.2f}" ry="{width * 0.145:.2f}" '
            f'fill="url(#orange)" stroke="#892f25" stroke-width="{max(0.7, width * 0.012):.2f}"/>'
        )
    return result


def rig_frame(detail: dict, i: int) -> list[str]:
    """A moving cross-section, looking along the net with the coast at left."""
    frame = detail["frames"][i]
    _, y0, z0 = frame["boom"][50]
    by_id = {leg["id"]: leg for leg in frame["lines"]}
    o3 = by_id["O3"]
    scale, cx, cz = 292, 675, 490
    origin = detail["wave"]["origin_x_m"]
    a, kx, ky, omega, phase = np.asarray(detail["wave"]["components"]).T
    y = np.linspace(y0 + 2.26, y0 - 2.26, 225)
    angle = kx * (50 - origin) + phase - omega * (i / FPS)
    surface = np.cos(y[:, None] * ky + angle) @ a
    top = [(cx - scale * (v - y0), cz - scale * (z - z0)) for v, z in zip(y, surface, strict=True)]
    poly = [(top[0][0], 940), *top, (top[-1][0], 940)]

    def project(p):
        return cx - scale * (p[1] - y0), cz - scale * (p[2] - z0)

    t = detail["excerpt_start_s"] + i / FPS
    info = detail["assumptions"]["bridle"]
    items = [
        rect(0, 0, 1920, 1080, NAVY),
        line(67, 70, 117, 70, MINT, 5),
        text(140, 80, "CENTRE POST   /   SIMULATED CROSS-SECTION", 25, MINT, 620, spacing=2.3),
        text(61, 172, "Two ties, two fittings on each buoy", 64, WHITE, 640, spacing=-1.9),
        text(1854, 78, clock(t), 30, WHITE, 600, align="end"),
        text(1854, 128, "Simulation time", 22, MIST, 450, align="end"),
        line(66, 215, 1854, 215),
        '<defs><clipPath id="detail"><rect x="48" y="228" width="1254" height="696" rx="12"/></clipPath></defs>',
        '<g clip-path="url(#detail)">',
        rect(48, 227, 1254, 697, "#0b3045"),
        f'<polygon points="{points(poly)}" fill="url(#ocean)"/>',
        path(top, "#75e8ec", 3),
        text(78, 284, "I1  /  INSHORE", 24, BLUE, 630, spacing=1),
        text(1272, 284, "O3  /  OFFSHORE", 24, AMBER, 630, align="end", spacing=1),
    ]
    for name in ("I1", "O3"):
        leg = by_id[name]
        lower = project(leg["bridle_lower"][1])
        upper = project(leg["bridle_upper"][1])
        x, z = project(leg["buoy_center"])
        raw = [project(p) for p in leg["nodes"][leg["chain_end"] :]]
        items += [path(raw, DEEP, 11), path(raw, WHITE, 6)]
        for branch, color in [("bridle_upper", AMBER), ("bridle_lower", MINT)]:
            coords = [project(p) for p in leg[branch]]
            items += [path(coords, DEEP, 11), path(coords, color, 6.5)]
        items += [
            line(*upper, *lower, DEEP, 17),
            line(*upper, *lower, "#efa058", 12),
            *buoy_mark(x, z, scale * info["float_diameter_m"]),
            dot(*upper, 12, DEEP, WHITE, 4),
            dot(*upper, 5, AMBER),
            dot(*lower, 14, DEEP, WHITE, 5),
            dot(*lower, 5, MINT),
        ]
    hi, lo = project(o3["bridle_upper"][0]), project(o3["bridle_lower"][0])
    items += [
        line(*hi, *lo, DEEP, 24),
        line(*hi, *lo, "#ef6c3c", 17),
        dot(*hi, 9, WHITE, DEEP, 3),
        dot(*lo, 9, WHITE, DEEP, 3),
        *buoy_mark(cx, cz - 15, 90),
        text(cx, hi[1] - 30, "Post top", 23, WHITE, 550, align="middle"),
        rect(cx - 77, lo[1] + 18, 154, 45, DEEP, 0.87, 8),
        text(cx, lo[1] + 49, "Post foot", 23, WHITE, 550, align="middle"),
        "</g>",
        text(1373, 302, "O3 · Offshore buoy", 38, WHITE, 620, spacing=-0.9),
        text(1373, 356, "Tension in each line", 26, MIST, 460),
    ]
    for k, (label, color, key) in enumerate(
        [
            ("Upper bridle", AMBER, "bridle_upper_N"),
            ("Lower bridle", MINT, "bridle_lower_N"),
            ("Rope to anchor", WHITE, "tension_N"),
        ]
    ):
        baseline = 438 + k * 159
        items += [
            line(1376, baseline - 9, 1432, baseline - 9, color, 6),
            text(1452, baseline, label, 27, color, 600),
            text(1373, baseline + 76, f"{o3[key] / 1000:.2f} kN", 60, WHITE, 620, spacing=-2),
        ]
    items += [
        line(66, 955, 1854, 955),
        text(
            67,
            1018,
            "The upper tie runs to the top fitting. The lower tie and mooring rope share the bottom fitting.",
            27,
            WHITE,
            500,
        ),
        text(1854, 1018, "Illustrative dimensions", 24, AMBER, 500, align="end"),
        rect(0, 1076, 1920 * (i + 1) / RIG, 4, MINT),
    ]
    return items


@dataclass
class Film:
    sim: dict
    detail: dict
    run: list[dict]
    traces: np.ndarray
    sea: np.ndarray
    section_y: np.ndarray
    envelope: np.ndarray

    @classmethod
    def read(cls):
        sim = json.loads(IRREGULAR.read_text())
        detail = json.loads(IRREGULAR.with_name("rig.json").read_text())
        if (
            len(detail["frames"]) != RIG + 1
            or {**detail["frames"][-1], "t_s": 0} != sim["frames"][0]
        ):
            raise ValueError("The rig and waterline shots don't align")
        traces = np.array(timeline(sim)["samples"])
        if len(traces) != BODY or sim["case"] != "swan-d" or sim["seed"] != 17:
            raise ValueError("The film expects SWAN D, seed 17, at 24 Hz")
        run = read_csv(DESTINATION / "d-17.csv")
        with np.load(DESTINATION / "d-17.npz", allow_pickle=False) as archive:
            if tuple(archive["line_ids"]) != IDS or int(archive["fps"]) != FPS:
                raise ValueError("Unexpected line order or playback rate")
            start = round(sim["excerpt_start_s"] * FPS)
            expected = archive["top_N"][start : start + BODY]
            actual = [[leg["tension_N"] for leg in f["lines"]] for f in sim["frames"][:-1]]
            np.testing.assert_allclose(expected, actual, rtol=0, atol=0.06)
            envelope = envelopes(archive["top_N"], archive["eta_m"], FPS)[:, 0, 1]
        wave = sim["wave"]
        a, kx, ky, omega, phase = np.asarray(wave["components"]).T
        y = np.linspace(-22, 22, 341)
        base = (50 - wave["origin_x_m"]) * kx + y[:, None] * ky + phase
        time = np.arange(BODY)[:, None] / FPS
        sea = (np.cos(time * omega) * a) @ np.cos(base).T + (np.sin(time * omega) * a) @ np.sin(
            base
        ).T
        return cls(sim, detail, run, traces, sea, y, envelope)

    def cutaway(self, i):
        frame = self.sim["frames"][i]
        x0 = 1536
        sy = 14.9
        sz = sy * 1.8
        level = 392
        floor = level + sz * self.sim["depth_m"]
        surface = list(zip(x0 - sy * self.section_y, level - sz * self.sea[i], strict=True))
        polygon = surface + [(surface[-1][0], floor), (surface[0][0], floor)]
        items = [
            text(1204, 299, "Centre cross-section", 29, WHITE, 600, spacing=-0.6),
            text(1866, 298, "Depth ×1.8", 21, MIST, 450, align="end"),
            f'<polygon points="{points(polygon)}" fill="url(#ocean)"/>',
            path(surface, "#89ebec", 3),
            line(1208, level, 1864, level, "#8bbacb", 1.5, 'stroke-dasharray="8 8" opacity=".7"'),
            rect(1208, floor, 656, 24, "url(#bed)"),
            line(1208, floor, 1864, floor, "#83b8c7", 2),
            text(1208, 640, "I1  ·  Inshore", 24, BLUE, 600),
            text(1864, 640, "O3  ·  Offshore", 24, AMBER, 550, align="end"),
            text(1536, 640, "7.1 m bed", 22, MIST, 500, align="middle"),
        ]

        def project(p):
            return (x0 - sy * p[1], level - sz * p[2])

        for name, color in (("I1", BLUE), ("O3", AMBER)):
            leg = next(item for item in frame["lines"] if item["id"] == name)
            nodes = [project(p) for p in leg["nodes"]]
            n = leg["chain_end"]
            items += [
                path(nodes, DEEP, 8),
                path(nodes[: n + 1], color, 6),
                path(nodes[n:], color, 3.5),
                dot(*nodes[n], 5, color, DEEP, 1.5),
                dot(*nodes[0], 9, color, DEEP, 3),
                path([project(p) for p in leg["bridle_upper"]], AMBER, 2.6),
                path([project(p) for p in leg["bridle_lower"]], MINT, 2.6),
                line(*nodes[-1], *project(leg["bridle_upper"][1]), WHITE, 2),
                dot(*project(leg["bridle_upper"][1]), 2.5, AMBER, DEEP, 1),
                dot(*nodes[-1], 3, DEEP, WHITE, 1.3),
                *buoy_mark(*project(leg["buoy_center"]), 10),
            ]
        screen = frame["boom"][50]
        x, z = project(screen)
        items += [
            line(x, z - sz * 0.5, x, z + sz, WHITE, 5),
            dot(x, z, 5, "#ff793f", WHITE, 1.5),
            dot(x, z + sz, 4.5, WHITE, DEEP, 1),
            line(x, z - 19, x, z - 36, WHITE, 1.5),
            text(x, z - 45, "Net", 21, WHITE, 600, align="middle"),
            line(1211, 685, 1267, 685, AMBER, 6),
            text(1282, 693, "10 m chain", 22, MIST),
            line(1465, 685, 1521, 685, AMBER, 3),
            text(1536, 693, "25 m rope", 22, MIST),
            line(1712, 685, 1856, 685, BLUE, 2.5),
            path([(1723, 678), (1712, 685), (1723, 692)], BLUE, 2.5),
            text(1780, 676, "Shore", 20, BLUE, 500, align="middle"),
        ]
        return items

    def playback(self, i):
        top, horizontal, vertical, _, upper, lower = self.traces[i]
        frame = self.sim["frames"][i]
        t = frame["t_s"]
        items = [
            rect(1152, 0, 768, 1080, NAVY),
            rect(0, 720, 1152, 360, DEEP),
            rect(0, 0, 1152, 147, "url(#veil)"),
            dot(47, 49, 7, AMBER),
            text(68, 58, "HALF MOON BAY   /   100 m TEST SECTION", 24, WHITE, 600, spacing=1.4),
            text(1107, 59, clock(self.sim["excerpt_start_s"] + t), 30, WHITE, 600, align="end"),
            text(1204, 60, "O3   /   ROPE AT BUOY EYE", 25, MINT, 650, spacing=1.8),
            text(1200, 157, f"{top / 1000:.2f}", 97, WHITE, 650, spacing=-3),
            text(1493, 155, "kN", 44, MIST, 500),
            text(1868, 102, "Anchor pull", 24, MIST, 550, align="end"),
            text(1868, 145, f"{horizontal / 1000:.2f} kN horizontal", 25, WHITE, 550, align="end"),
            text(1868, 186, f"{vertical / 1000:.2f} kN vertical", 25, WHITE, 550, align="end"),
            text(1204, 208, f"Upper {upper / 1000:.1f} kN", 22, AMBER, 550),
            text(1393, 208, f"Lower {lower / 1000:.1f} kN", 22, MINT, 550),
            line(1204, 237, 1866, 237),
            *self.cutaway(i),
            line(1152, 720, 1920, 720),
            text(1204, 778, "All six lines", 30, WHITE, 600, spacing=-0.6),
            text(1866, 778, "Buoy-eye tension  /  kN", 23, MIST, 500, align="end"),
        ]
        for n, leg in enumerate(frame["lines"]):
            x = 1204 + (n // 3) * 347
            y = 833 + (n % 3) * 61
            c = AMBER if leg["id"] == "O3" else BLUE if leg["id"] == "I1" else MINT
            items += [
                text(x, y, leg["id"], 23, c, 600),
                rect(x + 49, y - 15, 157, 10, RULE, radius=5),
                rect(x + 49, y - 15, 157 * leg["tension_N"] / 40000, 10, c, radius=5),
                text(x + 308, y, f"{leg['tension_N'] / 1000:.2f}", 25, WHITE, 550, align="end"),
            ]
        items += [
            text(50, 778, "O3 mooring rope over 20 seconds", 30, WHITE, 600, spacing=-0.65),
            text(1105, 778, f"{t:05.2f} s", 28, MINT, 600, align="end"),
        ]
        for load in (0, 20, 40):
            y = 947 - load * 3.25
            items += [
                line(119, y, 1104, y, RULE, 1.2),
                text(102, y + 8, load, 22, MIST, 450, align="end"),
            ]
        curve = [
            (119 + 985 * n / BODY, 947 - 3.25 * v / 1000) for n, v in enumerate(self.traces[:, 0])
        ]
        x, y = curve[i]
        items += [
            text(58, 806, "kN", 20, MIST, 450),
            path(curve, "#426d75", 3),
            f'<polygon points="{points([(119, 947), *curve[: i + 1], (x, 947)])}" fill="url(#fill)"/>',
            path(curve[: i + 1], MINT, 4),
            line(x, 816, x, 947, AMBER, 2),
            dot(x, y, 8, AMBER, WHITE, 2.5),
        ]
        for secs in range(0, 21, 5):
            x = 119 + 985 * secs / 20
            items.append(text(x, 980, f"{secs} s", 21, MIST, 450, align="middle"))
        items += [
            rect(0, 1008, 1920, 72, "#0d3043"),
            text(54, 1053, f"SWAN D   /   SEED {self.sim['seed']}", 23, MINT, 650, spacing=1),
            text(
                388,
                1053,
                f"Local Hs {self.sim['wave']['hs_m']:.2f} m     ·     Current {self.sim['current_mps']:g} m/s     ·     Wind {self.sim['wind_mps']:g} m/s     ·     Blockage {100 * self.sim['blocked_fraction']:g}%",
                24,
                WHITE,
                500,
            ),
            text(1864, 1053, "Illustrative rigging and loads", 23, AMBER, 500, align="end"),
        ]
        return items

    def ending(self, i):
        full, early = self.run[:2]
        maximum = float(full["peak_240hz_N"]) / 1000
        fraction = (i + 1) / OUTRO
        reveal = fraction
        limit = max(10, math.ceil(maximum / 10) * 10)

        def y(n):
            return 779 - n * 356 / limit

        def x(n):
            return 92 + 1080 * n / 1800

        graph = [(x(n), y(v / 1000)) for n, v in enumerate(self.envelope)]
        end = math.ceil(len(graph) * reveal)
        items = [
            rect(0, 0, 1920, 1080, NAVY),
            line(84, 103, 134, 103, MINT, 5),
            text(158, 112, "HALF MOON BAY   /   SWAN D  ·  SEED 17", 26, MINT, 600, spacing=2.5),
            text(
                78,
                255,
                "The largest pull came later"
                if float(full["time_s"]) > 180
                else "Peak pull across six moorings",
                80,
                WHITE,
                650,
                spacing=-2.7,
            ),
            text(
                84,
                322,
                "Highest buoy-eye tension across all six mooring ropes",
                36,
                MIST,
                450,
                spacing=-0.6,
            ),
            text(88, 418, "First 3 min", 24, AMBER, 600),
            rect(92, 452, 108, 327, AMBER, 0.095),
        ]
        for v in range(0, limit + 1, 10):
            items += [line(92, y(v), 1172, y(v)), text(76, y(v) + 8, v, 21, MIST, 450, align="end")]
        for m in (0, 5, 10, 15, 20, 25, 30):
            items.append(text(x(m * 60), 821, f"{m} min", 22, MIST, align="middle"))
        items += [
            path(graph, "#32556b", 1.8),
            path(graph[:end], MINT, 2.1),
            dot(*graph[end - 1], 6, MINT),
            line(1244, 394, 1244, 820, RULE, 2),
        ]
        for j, (row, title, color) in enumerate(
            ((early, "First 3 minutes", AMBER), (full, "Full 30 minutes", MINT))
        ):
            pos = float(row["time_s"])
            val = float(row["peak_240hz_N"]) / 1000
            px, py = x(pos), y(val)
            labelY = 422 + j * 231
            items += [
                dot(px, py, 9, color, DEEP, 2.5),
                text(1312, labelY, title, 31, color, 600),
                text(1308, labelY + 94, f"{val:.2f} kN", 83, WHITE, 620, spacing=-2.5),
                text(1313, labelY + 140, f"{row['line']} at {clock(pos)}", 27, MIST),
            ]
        if not 0 < maximum <= 90:
            raise ValueError("Revise the film scale for the new run")
        return items + [
            text(
                90,
                896,
                "Peak each second, kN  ·  24 Hz trace, 240 Hz peak labels",
                24,
                MIST,
                450,
            ),
            line(84, 949, 1836, 949),
            text(
                84,
                1011,
                "Assumed moorings and local sea state. Field measurements are needed to establish actual loads.",
                27,
                WHITE,
                500,
            ),
        ]

    def overlay(self, index, camera):
        if index < INTRO:
            view = camera[index]
            if view["frame"] != index + 1:
                raise ValueError("Unmatched survey frame")
            return document(opener(index, view["px_per_m"]))
        if index < INTRO + RIG:
            return document(rig_frame(self.detail, index - INTRO))
        if index < INTRO + RIG + BODY:
            return document(self.playback(index - INTRO - RIG))
        return document(self.ending(index - INTRO - RIG - BODY))


def draw(film: Film, indices: range | list[int], jobs: int):
    camera = json.loads((SITE / "camera.json").read_text())
    if len(camera) != INTRO:
        raise ValueError("The survey shot must cover six seconds")
    folder = WORK / "graphics"
    folder.mkdir(exist_ok=True, parents=True)

    def render(i):
        if i < 0 or i >= COUNT:
            raise ValueError("Frame outside combined movie")
        svg = film.overlay(i, camera)
        subprocess.run(
            ["barrier-svg", "--resources-dir", ".", "-", folder / f"{i + 1:04d}.png"],
            input=svg.encode(),
            check=True,
        )

    with ThreadPoolExecutor(max_workers=jobs) as threads:
        for n, _ in enumerate(threads.map(render, indices), 1):
            if n % 120 == 0:
                print(f"Graphics: {n}/{len(indices)}", flush=True)


def encode(*, use_png: bool = False, quality: int = 20):
    source = (
        ["-framerate", str(FPS), "-start_number", "1", "-i", "build/movie-irregular/%04d.png"]
        if use_png
        else ["-i", "reports/irregular.mp4"]
    )
    for folder, count in [(SITE, INTRO), (WORK / "graphics", COUNT)]:
        if not all((folder / f"{i:04d}.png").is_file() for i in range(1, count + 1)):
            raise ValueError(f"Incomplete frames in {folder}")
    graph = (
        f"[0:v]trim=end_frame={INTRO},setpts=PTS-STARTPTS,setsar=1,format=rgb24,tpad=stop_mode=clone:stop={RIG}[map];"
        f"[1:v]trim=end_frame={BODY},setpts=PTS-STARTPTS,setsar=1,format=rgb24,pad=1920:1080:0:0,"
        f"tpad=stop_mode=clone:stop={OUTRO}[film];"
        f"[map][film]concat=n=2:v=1:a=0,settb=expr=1/{FPS},setpts=N[background];"
        f"[background][2:v]overlay=0:0:format=rgb:shortest=1,format=yuv420p[v]"
    )
    target = WORK / "barrier.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-xerror",
            "-y",
            "-framerate",
            str(FPS),
            "-start_number",
            "1",
            "-i",
            SITE / "%04d.png",
            *source,
            "-framerate",
            str(FPS),
            "-start_number",
            "1",
            "-i",
            WORK / "graphics/%04d.png",
            "-filter_complex_threads",
            "3",
            "-filter_complex",
            graph,
            "-map",
            "[v]",
            "-an",
            "-frames:v",
            str(COUNT),
            "-r",
            str(FPS),
            "-c:v",
            "libx264",
            "-threads",
            "6",
            "-crf",
            str(quality),
            "-preset",
            "medium",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-metadata",
            "title=Half Moon Bay | Simulated waves and mooring loads",
            target,
        ],
        check=True,
    )
    count = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=nb_frames",
            "-of",
            "csv=p=0",
            target,
        ],
        text=True,
    )
    if int(count) != COUNT:
        raise ValueError(f"Combined movie has {count.strip()} frames, expected {COUNT}")
    target.replace(REPORT)
    print(REPORT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--quality", type=int, default=20, help="H.264 constant rate factor")
    parser.add_argument(
        "--use-png",
        action="store_true",
        help="Use original build/movie-irregular PNGs instead of the archived MP4",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--encode-only", action="store_true")
    mode.add_argument(
        "--preview", nargs="+", type=int, help="Build specific 1-based graphic frames only"
    )
    args = parser.parse_args()
    if not args.encode_only:
        draw(
            Film.read(), [i - 1 for i in args.preview] if args.preview else range(COUNT), args.jobs
        )
    if not args.preview:
        encode(use_png=args.use_png, quality=args.quality)


if __name__ == "__main__":
    main()
