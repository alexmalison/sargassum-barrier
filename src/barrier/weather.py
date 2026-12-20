"""Co-time the June 2024 offshore weather records and relate directions to the main barrier."""

import bisect
import csv
import json
import math
import statistics
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

from pyproj import Geod

from .survey import MAIN, read_marks, sorted_ends_south_first

SOURCE = Path("data/metocean")
SOURCES = SOURCE / "sources.json"
TIMELINE = SOURCE / "hmb_project_2024_timeline.json"
DERIVED = Path("data/derived/weather")
REPORT = Path("reports/weather.html")
TEMPLATE = Path(__file__).with_suffix(".html")

GEOD = Geod(ellps="WGS84")
LOCAL = timedelta(hours=-5)
START = datetime(2024, 6, 3, tzinfo=UTC)
END = datetime(2024, 6, 23, tzinfo=UTC)
PERIODS = {
    "calm": (datetime(2024, 6, 3, tzinfo=UTC), datetime(2024, 6, 7, tzinfo=UTC)),
    "storm": (datetime(2024, 6, 16, tzinfo=UTC), datetime(2024, 6, 20, tzinfo=UTC)),
}
UNITS = {
    "hs": "m",
    "tm": "s",
    "tp": "s",
    "wave_dir": "deg_true_from",
    "wind": "m/s",
    "gust": "m/s",
    "wind_dir": "deg_true_from",
    "current": "m/s",
    "current_dir": "deg_true_toward",
    "pressure": "hPa",
    "ssh": "m",
}


def parse_time(text: str) -> datetime:
    return datetime.strptime(text.strip(), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


def iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def wrap(angle: float) -> float:
    """Signed angle in (-180, 180]."""
    a = (angle + 180) % 360 - 180
    return 180.0 if a == -180 else a


@dataclass(frozen=True)
class Site:
    key: str
    label: str
    kind: str
    lat: float
    lon: float
    note: str
    distance_km: float = 0.0
    bearing_deg: float = 0.0


@dataclass
class Series:
    key: str
    label: str
    site: str
    quantity: str
    kind: str
    file: str
    field: str
    tolerance_min: float
    times: list[datetime] = field(default_factory=list)
    values: list[float] = field(default_factory=list)

    @property
    def unit(self) -> str:
        return UNITS[self.quantity]

    def nearest(self, t: datetime) -> tuple[datetime, float] | None:
        i = bisect.bisect_left(self.times, t)
        best = None
        for j in (i - 1, i):
            if 0 <= j < len(self.times):
                gap = abs((self.times[j] - t).total_seconds())
                if best is None or gap < best[0]:
                    best = (gap, j)
        if best is None or best[0] > self.tolerance_min * 60:
            return None
        return self.times[best[1]], self.values[best[1]]


@dataclass(frozen=True)
class Barrier:
    """Chord of the drawn main alignment, south end first."""

    bearing_deg: float
    seaward_normal_deg: float
    length_m: float
    mid_lat: float
    mid_lon: float
    vertices: int

    def incidence(self, from_deg: float) -> float:
        """Angle of a FROM direction from the seaward normal. Positive is clockwise."""
        return round(wrap(from_deg - self.seaward_normal_deg), 1)

    def components(self, speed: float, toward_deg: float) -> tuple[float, float]:
        """Along-line (toward the north end) and shoreward parts of a TOWARD vector."""
        along = speed * math.cos(math.radians(toward_deg - self.bearing_deg))
        shoreward = speed * math.cos(math.radians(toward_deg - self.seaward_normal_deg - 180))
        return round(along, 4), round(shoreward, 4)


def main_barrier() -> Barrier:
    lines = [m for m in read_marks() if m.layer == MAIN and m.label == "Main Barrier"]
    if len(lines) != 1:
        raise ValueError("Expected one drawn main barrier")
    coords = sorted_ends_south_first(list(lines[0].coords))
    (lon0, lat0), (lon1, lat1) = coords[0], coords[-1]
    bearing, _, chord = GEOD.inv(lon0, lat0, lon1, lat1)
    length = sum(GEOD.inv(*a, *b)[2] for a, b in zip(coords, coords[1:]))
    mid_lon, mid_lat, _ = GEOD.fwd(lon0, lat0, bearing, chord / 2)
    bearing %= 360
    if not 0 < bearing < 90:
        raise ValueError("Expected a NNE-trending main barrier")
    return Barrier(
        round(bearing, 2),
        round((bearing + 90) % 360, 2),
        round(length, 1),
        round(mid_lat, 6),
        round(mid_lon, 6),
        len(coords),
    )


def sites(meta: dict, barrier: Barrier) -> dict[str, Site]:
    d = meta["datasets"]
    met, waves, era = (
        d["june2024_iem_metar"]["stations"],
        d["june2024_openmeteo_waves"]["models"],
        d["june2024_era5_wind"]["grid_points"],
    )
    hycom, alt = (
        d["june2024_hycom_currents_ssh"]["grid_points"],
        d["june2024_altimetry_geostrophic"]["grid_points"],
    )
    ndbc = d["june2024_ndbc_42056"]["coordinates"]
    raw = [
        (
            "ndbc",
            "NDBC 42056 buoy",
            "observed",
            ndbc["lat"],
            ndbc["lon"],
            f"Deep-water buoy in {ndbc['water_depth_m']} m. Anemometer about 3.8 m above sea level.",
        ),
        (
            "mmcz",
            "MMCZ Cozumel airport",
            "observed",
            met["MMCZ"]["lat"],
            met["MMCZ"]["lon"],
            "METAR over land, 10 m anemometer. No reports overnight.",
        ),
        (
            "mmun",
            "MMUN Cancún airport",
            "observed",
            met["MMUN"]["lat"],
            met["MMUN"]["lon"],
            "METAR over land, 10 m anemometer.",
        ),
        (
            "mfwam",
            "MFWAM 1/12° cell",
            "model",
            waves["meteofrance_wave"]["grid_lat"],
            waves["meteofrance_wave"]["grid_lon"],
            "Météo-France wave model via Open-Meteo, about 9 km grid.",
        ),
        (
            "ecwam",
            "ECMWF WAM 0.25° cell",
            "model",
            waves["ecmwf_wam025"]["grid_lat"],
            waves["ecmwf_wam025"]["grid_lon"],
            "ECMWF wave model via Open-Meteo, about 27 km grid.",
        ),
        (
            "era5_ocean",
            "ERA5 open-water cell",
            "reanalysis",
            era["open_ocean_cozumel_channel"]["grid_lat"],
            era["open_ocean_cozumel_channel"]["grid_lon"],
            "0.25° reanalysis, 10 m wind.",
        ),
        (
            "era5_coast",
            "ERA5 coastal cell",
            "reanalysis",
            era["coastal_mixed_cell"]["grid_lat"],
            era["coastal_mixed_cell"]["grid_lon"],
            "0.25° reanalysis cell mixing land and sea, 10 m wind.",
        ),
        (
            "hycom_near",
            "HYCOM nearest wet cell",
            "model",
            hycom["nearest_wet_coastal_cell"]["lat"],
            hycom["nearest_wet_coastal_cell"]["lon"],
            "1/12° ocean analysis, surface layer, no tides.",
        ),
        (
            "hycom_west",
            "HYCOM western channel",
            "model",
            hycom["western_cozumel_channel"]["lat"],
            hycom["western_cozumel_channel"]["lon"],
            "1/12° ocean analysis, surface layer, no tides.",
        ),
        (
            "hycom_mid",
            "HYCOM mid-channel",
            "model",
            hycom["mid_cozumel_channel_jet"]["lat"],
            hycom["mid_cozumel_channel_jet"]["lon"],
            "1/12° ocean analysis, surface layer, no tides.",
        ),
        (
            "coastwatch",
            "CoastWatch altimetry",
            "satellite",
            alt["coastwatch"]["lat"],
            alt["coastwatch"]["lon"],
            "Daily 0.25° geostrophic current from sea level anomaly.",
        ),
        (
            "aoml",
            "AOML altimetry",
            "satellite",
            alt["aoml"]["lat"],
            alt["aoml"]["lon"],
            "Daily 0.20° geostrophic current.",
        ),
    ]
    result = {}
    for key, label, kind, lat, lon, note in raw:
        az, _, dist = GEOD.inv(barrier.mid_lon, barrier.mid_lat, lon, lat)
        result[key] = Site(
            key, label, kind, lat, lon, note, round(dist / 1000, 2), round(az % 360, 1)
        )
    return result


# key, label, site, quantity, file, column, tolerance (min)
SPECS = [
    (
        "obs_ndbc42056_hs_m",
        "42056 Hs",
        "ndbc",
        "hs",
        "june2024_ndbc_42056_stdmet.csv",
        "wvht_m",
        20,
    ),
    (
        "model_mfwam_hs_m",
        "MFWAM Hs",
        "mfwam",
        "hs",
        "june2024_offshore_waves_openmeteo.csv",
        "mfwam_hs_m",
        0,
    ),
    (
        "model_ecwam_hs_m",
        "ECWAM Hs",
        "ecwam",
        "hs",
        "june2024_offshore_waves_openmeteo.csv",
        "ecwam_hs_m",
        0,
    ),
    (
        "model_mfwam_windsea_hs_m",
        "MFWAM wind-sea Hs",
        "mfwam",
        "hs",
        "june2024_offshore_waves_openmeteo.csv",
        "mfwam_ww_hs_m",
        0,
    ),
    (
        "model_mfwam_swell_hs_m",
        "MFWAM swell Hs",
        "mfwam",
        "hs",
        "june2024_offshore_waves_openmeteo.csv",
        "mfwam_sw_hs_m",
        0,
    ),
    (
        "obs_ndbc42056_apd_s",
        "42056 APD (mean)",
        "ndbc",
        "tm",
        "june2024_ndbc_42056_stdmet.csv",
        "apd_s",
        20,
    ),
    (
        "model_mfwam_tm_s",
        "MFWAM Tm",
        "mfwam",
        "tm",
        "june2024_offshore_waves_openmeteo.csv",
        "mfwam_tm_s",
        0,
    ),
    (
        "model_ecwam_tm_s",
        "ECWAM Tm",
        "ecwam",
        "tm",
        "june2024_offshore_waves_openmeteo.csv",
        "ecwam_tm_s",
        0,
    ),
    (
        "obs_ndbc42056_dpd_s",
        "42056 DPD (dominant)",
        "ndbc",
        "tp",
        "june2024_ndbc_42056_stdmet.csv",
        "dpd_s",
        20,
    ),
    (
        "obs_ndbc42056_mwd_from_deg",
        "42056 MWD",
        "ndbc",
        "wave_dir",
        "june2024_ndbc_42056_stdmet.csv",
        "mwd_from_degT",
        20,
    ),
    (
        "model_mfwam_dir_from_deg",
        "MFWAM direction",
        "mfwam",
        "wave_dir",
        "june2024_offshore_waves_openmeteo.csv",
        "mfwam_dir_from_degT",
        0,
    ),
    (
        "model_ecwam_dir_from_deg",
        "ECWAM direction",
        "ecwam",
        "wave_dir",
        "june2024_offshore_waves_openmeteo.csv",
        "ecwam_dir_from_degT",
        0,
    ),
    (
        "obs_ndbc42056_wspd_m_s",
        "42056 wind",
        "ndbc",
        "wind",
        "june2024_ndbc_42056_stdmet.csv",
        "wspd_m_s",
        20,
    ),
    (
        "obs_mmcz_wspd_m_s",
        "MMCZ wind",
        "mmcz",
        "wind",
        "june2024_iem_metar_mmcz_mmun.csv",
        "wspd_m_s",
        45,
    ),
    (
        "obs_mmun_wspd_m_s",
        "MMUN wind",
        "mmun",
        "wind",
        "june2024_iem_metar_mmcz_mmun.csv",
        "wspd_m_s",
        45,
    ),
    (
        "reanalysis_era5_ocean_wspd10_m_s",
        "ERA5 open water",
        "era5_ocean",
        "wind",
        "june2024_offshore_wind_era5.csv",
        "era5_ocean_wspd10_m_s",
        0,
    ),
    (
        "reanalysis_era5_coast_wspd10_m_s",
        "ERA5 coastal",
        "era5_coast",
        "wind",
        "june2024_offshore_wind_era5.csv",
        "era5_coast_wspd10_m_s",
        0,
    ),
    (
        "obs_ndbc42056_gust_m_s",
        "42056 gust",
        "ndbc",
        "gust",
        "june2024_ndbc_42056_stdmet.csv",
        "gst_m_s",
        20,
    ),
    (
        "obs_mmcz_gust_m_s",
        "MMCZ gust",
        "mmcz",
        "gust",
        "june2024_iem_metar_mmcz_mmun.csv",
        "gust_m_s",
        45,
    ),
    (
        "reanalysis_era5_ocean_gust10_m_s",
        "ERA5 open-water gust",
        "era5_ocean",
        "gust",
        "june2024_offshore_wind_era5.csv",
        "era5_ocean_gust10_m_s",
        0,
    ),
    (
        "obs_ndbc42056_wdir_from_deg",
        "42056 wind direction",
        "ndbc",
        "wind_dir",
        "june2024_ndbc_42056_stdmet.csv",
        "wdir_from_degT",
        20,
    ),
    (
        "obs_mmcz_wdir_from_deg",
        "MMCZ wind direction",
        "mmcz",
        "wind_dir",
        "june2024_iem_metar_mmcz_mmun.csv",
        "wdir_from_degT",
        45,
    ),
    (
        "reanalysis_era5_ocean_wdir_from_deg",
        "ERA5 open-water direction",
        "era5_ocean",
        "wind_dir",
        "june2024_offshore_wind_era5.csv",
        "era5_ocean_wdir_from_degT",
        0,
    ),
    (
        "model_hycom_near_spd_m_s",
        "HYCOM near",
        "hycom_near",
        "current",
        "june2024_offshore_currents_ssh_hycom.csv",
        "near_20.40N_87.28W_spd_m_s",
        0,
    ),
    (
        "model_hycom_west_spd_m_s",
        "HYCOM west channel",
        "hycom_west",
        "current",
        "june2024_offshore_currents_ssh_hycom.csv",
        "westch_20.40N_87.20W_spd_m_s",
        0,
    ),
    (
        "model_hycom_mid_spd_m_s",
        "HYCOM mid-channel",
        "hycom_mid",
        "current",
        "june2024_offshore_currents_ssh_hycom.csv",
        "midch_20.40N_87.12W_spd_m_s",
        0,
    ),
    (
        "satellite_coastwatch_spd_m_s",
        "CoastWatch geostrophic",
        "coastwatch",
        "current",
        "june2024_altimetry_geostrophic_coastwatch_aoml.csv",
        "cw_spd_m_s",
        720,
    ),
    (
        "satellite_aoml_spd_m_s",
        "AOML geostrophic",
        "aoml",
        "current",
        "june2024_altimetry_geostrophic_coastwatch_aoml.csv",
        "aoml_spd_m_s",
        720,
    ),
    (
        "model_hycom_near_dir_toward_deg",
        "HYCOM near direction",
        "hycom_near",
        "current_dir",
        "june2024_offshore_currents_ssh_hycom.csv",
        "near_20.40N_87.28W_dir_toward_degT",
        0,
    ),
    (
        "model_hycom_west_dir_toward_deg",
        "HYCOM west direction",
        "hycom_west",
        "current_dir",
        "june2024_offshore_currents_ssh_hycom.csv",
        "westch_20.40N_87.20W_dir_toward_degT",
        0,
    ),
    (
        "model_hycom_mid_dir_toward_deg",
        "HYCOM mid direction",
        "hycom_mid",
        "current_dir",
        "june2024_offshore_currents_ssh_hycom.csv",
        "midch_20.40N_87.12W_dir_toward_degT",
        0,
    ),
    (
        "satellite_coastwatch_dir_toward_deg",
        "CoastWatch direction",
        "coastwatch",
        "current_dir",
        "june2024_altimetry_geostrophic_coastwatch_aoml.csv",
        "cw_dir_toward_degT",
        720,
    ),
    (
        "satellite_aoml_dir_toward_deg",
        "AOML direction",
        "aoml",
        "current_dir",
        "june2024_altimetry_geostrophic_coastwatch_aoml.csv",
        "aoml_dir_toward_degT",
        720,
    ),
    (
        "model_hycom_near_ssh_m",
        "HYCOM near surface elevation",
        "hycom_near",
        "ssh",
        "june2024_offshore_currents_ssh_hycom.csv",
        "near_20.40N_87.28W_ssh_m",
        0,
    ),
    (
        "obs_ndbc42056_pres_hpa",
        "42056 pressure",
        "ndbc",
        "pressure",
        "june2024_ndbc_42056_stdmet.csv",
        "pres_hpa",
        20,
    ),
    (
        "obs_mmcz_altimeter_hpa",
        "MMCZ altimeter (QNH)",
        "mmcz",
        "pressure",
        "june2024_iem_metar_mmcz_mmun.csv",
        "altimeter_hpa",
        45,
    ),
    (
        "reanalysis_era5_ocean_mslp_hpa",
        "ERA5 open-water MSLP",
        "era5_ocean",
        "pressure",
        "june2024_offshore_wind_era5.csv",
        "era5_ocean_mslp_hpa",
        0,
    ),
]
STATION = {"mmcz": "MMCZ", "mmun": "MMUN"}
SPEED_FOR = {
    "model_hycom_near_dir_toward_deg": "model_hycom_near_spd_m_s",
    "model_hycom_west_dir_toward_deg": "model_hycom_west_spd_m_s",
    "model_hycom_mid_dir_toward_deg": "model_hycom_mid_spd_m_s",
    "satellite_coastwatch_dir_toward_deg": "satellite_coastwatch_spd_m_s",
    "satellite_aoml_dir_toward_deg": "satellite_aoml_spd_m_s",
}


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def load_series(root: Path = SOURCE, site_kinds: dict[str, str] | None = None) -> dict[str, Series]:
    tables: dict[str, list[dict[str, str]]] = {}
    result = {}
    for key, label, site, quantity, name, column, tol in SPECS:
        rows = tables.setdefault(name, read_rows(root / name))
        kind = (site_kinds or {}).get(site) or key.split("_", 1)[0]
        s = Series(key, label, site, quantity, kind, name, column, tol)
        for r in rows:
            if site in STATION and r["station_id"] != STATION[site]:
                continue
            text = r[column].strip()
            if not text:
                continue
            value = float(text)
            # METAR calm reports carry 0 kt and direction 0, so the direction is undefined.
            if quantity == "wind_dir" and site in STATION and float(r["wspd_m_s"] or "nan") == 0:
                continue
            if not math.isfinite(value):
                raise ValueError(f"{name}:{column} has a non-finite value")
            s.times.append(parse_time(r["time_utc"]))
            s.values.append(value)
        if not s.times or any(a >= b for a, b in zip(s.times, s.times[1:])):
            raise ValueError(f"{key}: expected strictly increasing times")
        result[key] = s
    return result


def period_of(t: datetime) -> str:
    for name, (a, b) in PERIODS.items():
        if a <= t < b:
            return name
    return ""


def hourly(series: dict[str, Series], barrier: Barrier) -> list[dict]:
    rows = []
    t = START
    while t < END:
        local = t + LOCAL
        row: dict = {
            "time_utc": iso(t),
            "local_time_utc_minus_5": local.strftime("%Y-%m-%dT%H:%M"),
            "period": period_of(t),
        }
        for key, s in series.items():
            hit = s.nearest(t)
            row[key] = hit[1] if hit else None
            if hit and s.quantity in ("wave_dir", "wind_dir"):
                row[key.replace("_from_deg", "_rel_seaward_normal_deg")] = barrier.incidence(hit[1])
            elif s.quantity in ("wave_dir", "wind_dir"):
                row[key.replace("_from_deg", "_rel_seaward_normal_deg")] = None
            if s.quantity == "current_dir":
                speed = series[SPEED_FOR[key]].nearest(t)
                along, shore = (
                    barrier.components(speed[1], hit[1]) if hit and speed else (None, None)
                )
                stem = key.replace("_dir_toward_deg", "")
                row[f"{stem}_along_barrier_m_s"] = along
                row[f"{stem}_shoreward_m_s"] = shore
        rows.append(row)
        t += timedelta(hours=1)
    return rows


def summarize(series: dict[str, Series]) -> list[dict]:
    rows = []
    for key, s in series.items():
        if s.quantity.endswith("dir"):
            continue
        for name, (a, b) in PERIODS.items():
            pts = [(t, v) for t, v in zip(s.times, s.values) if a <= t < b]
            if not pts:
                continue
            values = [v for _, v in pts]
            peak = max(pts, key=lambda p: p[1])
            rows.append(
                {
                    "series": key,
                    "label": s.label,
                    "kind": s.kind,
                    "quantity": s.quantity,
                    "unit": s.unit,
                    "period": name,
                    "window_utc": f"{iso(a)}/{iso(b)}",
                    "n": len(values),
                    "mean": round(statistics.fmean(values), 3),
                    "median": round(statistics.median(values), 3),
                    "min": min(values),
                    "max": max(values),
                    "time_of_max_utc": iso(peak[0]),
                }
            )
    return rows


def peak_time(s: Series, period: str) -> datetime:
    a, b = PERIODS[period]
    return max((p for p in zip(s.times, s.values) if a <= p[0] < b), key=lambda p: p[1])[0]


def snapshot_times(series: dict[str, Series]) -> list[tuple[str, datetime, str]]:
    """Calm and storm instants on HYCOM analysis steps so every source can contribute."""
    ec, mf = (
        peak_time(series["model_ecwam_hs_m"], "storm"),
        peak_time(series["model_mfwam_hs_m"], "storm"),
    )
    ndbc = peak_time(series["obs_ndbc42056_hs_m"], "storm")
    ndbc_step = (ndbc + timedelta(minutes=90)).replace(minute=0, second=0)
    ndbc_step -= timedelta(hours=ndbc_step.hour % 3)
    mmcz = peak_time(series["obs_mmcz_wspd_m_s"], "storm")
    mmcz_step = (mmcz + timedelta(minutes=90)).replace(minute=0, second=0)
    mmcz_step -= timedelta(hours=mmcz_step.hour % 3)
    chosen = [
        ("calm-a", datetime(2024, 6, 4, 12, tzinfo=UTC), "Calm window. 07:00 local."),
        (
            "calm-b",
            datetime(2024, 6, 5, 18, tzinfo=UTC),
            "Calm window. 13:00 local on the day of the ready-for-deployment mailing.",
        ),
        ("storm-a", mmcz_step, f"HYCOM step nearest the MMCZ storm maximum at {iso(mmcz)}."),
        ("storm-b", ndbc_step, f"HYCOM step nearest the 42056 Hs maximum at {iso(ndbc)}."),
        ("storm-c", ec, "ECWAM Hs maximum."),
        (
            "storm-d",
            datetime(2024, 6, 17, 15, tzinfo=UTC),
            "10:00 local on 17 June, the project-reported deployment start date.",
        ),
        ("storm-e", mf, "MFWAM Hs maximum."),
        (
            "storm-f",
            datetime(2024, 6, 19, 12, tzinfo=UTC),
            "Late in the storm window. 07:00 local.",
        ),
    ]
    seen, result = set(), []
    for sid, t, why in sorted(chosen, key=lambda c: c[1]):
        if t in seen:
            result[-1] = (result[-1][0], t, result[-1][2] + " " + why)
            continue
        seen.add(t)
        result.append((sid, t, why))
    return result


MISSING = [
    (
        "hs",
        "m",
        "Significant wave height at the barrier line after reef transformation. Needs a nearshore wave model or a local gauge.",
    ),
    (
        "tp",
        "s",
        "Peak period near the site. Both wave models give mean period only for June 2024. The 42056 dominant period is from a buoy 250 km away.",
    ),
    (
        "current",
        "m/s",
        "Current at the barrier inside the reef. HYCOM's nearest cell is several kilometres offshore and resolves no reef or bay.",
    ),
    (
        "water_level",
        "m",
        "Observed water level for June 2024. No public local gauge record was found. HYCOM elevation excludes tides.",
    ),
    (
        "wind",
        "m/s",
        "Wind at the bay. Airport, buoy and reanalysis winds come from other places and heights.",
    ),
    (
        "sargassum_load",
        "kg/m",
        "Retained sargassum amount on the barrier during the event. No measurement found.",
    ),
]


def snapshots(series: dict[str, Series], site_map: dict[str, Site], barrier: Barrier) -> list[dict]:
    rows = []
    for sid, t, why in snapshot_times(series):
        base = {
            "snapshot": sid,
            "period": period_of(t),
            "time_utc": iso(t),
            "local_time_utc_minus_5": (t + LOCAL).strftime("%Y-%m-%dT%H:%M"),
            "selection": why,
        }
        for key, s in series.items():
            site = site_map[s.site]
            hit = s.nearest(t)
            row = {
                **base,
                "series": key,
                "label": s.label,
                "kind": s.kind,
                "site": site.label,
                "distance_km": site.distance_km,
                "bearing_from_barrier_deg": site.bearing_deg,
                "quantity": s.quantity,
                "value_si": None,
                "unit": s.unit,
                "source_file": f"data/metocean/{s.file}",
                "source_field": s.field,
                "source_time_utc": "",
                "offset_min": None,
                "rel_seaward_normal_deg": None,
                "along_barrier_m_s": None,
                "shoreward_m_s": None,
                "status": "absent",
            }
            if hit:
                row.update(
                    value_si=hit[1],
                    source_time_utc=iso(hit[0]),
                    offset_min=round((hit[0] - t).total_seconds() / 60),
                    status="present",
                )
                if s.quantity in ("wave_dir", "wind_dir"):
                    row["rel_seaward_normal_deg"] = barrier.incidence(hit[1])
                if s.quantity == "current_dir":
                    speed = series[SPEED_FOR[key]].nearest(t)
                    if speed:
                        row["along_barrier_m_s"], row["shoreward_m_s"] = barrier.components(
                            speed[1], hit[1]
                        )
            rows.append(row)
        for quantity, unit, note in MISSING:
            rows.append(
                {
                    **base,
                    "series": f"barrier_line_{quantity}",
                    "label": "Barrier line",
                    "kind": "missing",
                    "site": "Main barrier",
                    "distance_km": 0.0,
                    "bearing_from_barrier_deg": None,
                    "quantity": quantity,
                    "value_si": None,
                    "unit": unit,
                    "source_file": "",
                    "source_field": "",
                    "source_time_utc": "",
                    "offset_min": None,
                    "rel_seaward_normal_deg": None,
                    "along_barrier_m_s": None,
                    "shoreward_m_s": None,
                    "status": f"missing. {note}",
                }
            )
    return rows


def quality(series: dict[str, Series], meta: dict, root: Path = SOURCE) -> list[dict]:
    checks = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"check": name, "status": "ok" if ok else "note", "detail": detail})

    d = meta["datasets"]
    for key in (
        "june2024_ndbc_42056",
        "june2024_iem_metar",
        "june2024_openmeteo_waves",
        "june2024_era5_wind",
        "june2024_hycom_currents_ssh",
        "june2024_altimetry_geostrophic",
    ):
        rows = read_rows(root / d[key]["file"])
        add(
            f"{d[key]['file']} row count",
            len(rows) == d[key]["row_count"],
            f"{len(rows)} rows. Metadata lists {d[key]['row_count']}.",
        )
    metar = read_rows(root / "june2024_iem_metar_mmcz_mmun.csv")
    wind = [r for r in metar if r["wspd_kt"] and r["wspd_m_s"]]
    residual = max(abs(float(r["wspd_kt"]) * 0.514444 - float(r["wspd_m_s"])) for r in wind)
    add("METAR knots to m/s", residual < 0.006, f"Largest rounding residual {residual:.4f} m/s.")
    add(
        "METAR reports without wind",
        len(wind) == len(metar),
        f"{len(metar) - len(wind)} reports have no wind speed.",
    )
    calm = sum(float(r["wspd_m_s"]) == 0 for r in wind)
    add(
        "METAR calm reports",
        False,
        f"{calm} reports of 0 kt with direction 0. Their directions are dropped.",
    )
    mmcz = series["obs_mmcz_wspd_m_s"].times
    gaps = [b - a for a, b in zip(mmcz, mmcz[1:]) if b - a > timedelta(hours=3)]
    add(
        "MMCZ overnight gaps",
        False,
        f"{len(gaps)} gaps longer than 3 h, longest {max(gaps)}. Most span about 02 to 12 UTC.",
    )
    hy = series["model_hycom_near_spd_m_s"].times
    steps = sorted({int((b - a).total_seconds() // 3600) for a, b in zip(hy, hy[1:])})
    add(
        "HYCOM cadence",
        False,
        f"Steps of {steps} h. No analysis values between {iso(hy[15])} and {iso(hy[16])}.",
    )
    waves = read_rows(root / "june2024_offshore_waves_openmeteo.csv")
    empty = all(not r["ecwam_ww_hs_m"] and not r["ecwam_sw_hs_m"] for r in waves)
    add(
        "ECWAM partitions",
        not empty,
        "Wind-sea and swell columns are empty for every hour." if empty else "Present.",
    )
    ratios = {}
    for name in PERIODS:
        a, b = PERIODS[name]
        dpd, apd = series["obs_ndbc42056_dpd_s"], series["obs_ndbc42056_apd_s"]
        r = [x / y for t, x, y in zip(dpd.times, dpd.values, apd.values) if a <= t < b]
        if dpd.times != apd.times:
            raise ValueError("Expected matching 42056 wave times")
        ratios[name] = statistics.median(r)
    add(
        "42056 DPD/APD ratio",
        False,
        f"Median {ratios['calm']:.2f} calm and {ratios['storm']:.2f} storm. "
        "This ratio varies with sea state and is a poor basis for converting model Tm to Tp.",
    )
    for label, lat0, lon0, model in [
        (
            "ERA5 coastal request",
            20.40,
            -87.15,
            d["june2024_era5_wind"]["grid_points"]["coastal_mixed_cell"],
        ),
        ("ECWAM request", 20.40, -87.21, d["june2024_openmeteo_waves"]["models"]["ecmwf_wam025"]),
    ]:
        dist = GEOD.inv(lon0, lat0, model["grid_lon"], model["grid_lat"])[2] / 1000
        add(
            label,
            dist < 5,
            f"Requested {lat0}, {lon0}. Returned cell {model['grid_lat']}, {model['grid_lon']} is {dist:.1f} km away.",
        )
    ndbc = series["obs_ndbc42056_hs_m"]
    tmax = peak_time(ndbc, "storm")
    add(
        "Storm window labels",
        False,
        f"The 42056 Hs maximum {max(v for t, v in zip(ndbc.times, ndbc.values) if period_of(t) == 'storm')} m "
        f"at {iso(tmax)} is offshore. The project reports damage on a different local date.",
    )
    add(
        "Project timeline",
        False,
        "The public HMB timeline puts the deployment start and the sudden storm on 17 June local time, "
        "with a damage mailing on 18 June. Clock times are not given.",
    )
    for n in meta.get("quality_notes", []):
        checks.append({"check": "Source note", "status": "note", "detail": n})
    return checks


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows({k: ("" if v is None else v) for k, v in r.items()} for r in rows)


def viewer_payload(
    series: dict[str, Series],
    site_map: dict[str, Site],
    barrier: Barrier,
    snaps: list[dict],
    checks: list[dict],
    timeline: dict,
) -> dict:
    t0 = START.timestamp()
    return {
        "start": iso(START),
        "end": iso(END),
        "periods": {k: [iso(a), iso(b)] for k, (a, b) in PERIODS.items()},
        "barrier": barrier.__dict__,
        "sites": {k: s.__dict__ for k, s in site_map.items()},
        "series": {
            k: {
                "label": s.label,
                "site": s.site,
                "quantity": s.quantity,
                "kind": s.kind,
                "unit": s.unit,
                "field": f"{s.file}:{s.field}",
                "tolerance_min": s.tolerance_min,
                "t": [round((t.timestamp() - t0) / 60) for t in s.times],
                "v": s.values,
            }
            for k, s in series.items()
        },
        "snapshots": snaps,
        "checks": checks,
        "timeline": timeline["events"],
        "timeline_note": timeline["not_adopted"],
    }


def build(root: Path = SOURCE, derived: Path = DERIVED, report: Path = REPORT) -> dict:
    meta = json.loads((root / "sources.json").read_text())
    timeline = json.loads((root / "hmb_project_2024_timeline.json").read_text())
    barrier = main_barrier()
    site_map = sites(meta, barrier)
    series = load_series(root, {k: s.kind for k, s in site_map.items()})
    snaps = snapshots(series, site_map, barrier)
    checks = quality(series, meta, root)
    write_csv(derived / "june2024-hourly.csv", hourly(series, barrier))
    write_csv(derived / "june2024-snapshots.csv", snaps)
    write_csv(derived / "june2024-period-summary.csv", summarize(series))
    write_csv(
        derived / "sources-by-distance.csv",
        sorted(({**s.__dict__} for s in site_map.values()), key=lambda s: s["distance_km"]),
    )
    (derived / "barrier-reference.json").write_text(
        json.dumps(
            {
                **barrier.__dict__,
                "source": "data/site/hmb-anchors-april-2026.kml, layer 'HMB Barrier Anchors', line 'Main Barrier'",
                "method": "WGS84 geodesic chord from the south to the north vertex. Seaward normal is the chord bearing plus 90 degrees.",
                "conventions": {
                    "rel_seaward_normal_deg": "FROM direction minus seaward normal, wrapped to (-180, 180]. 0 arrives square from seaward. Beyond ±90 arrives from the landward side.",
                    "along_barrier_m_s": "TOWARD vector projected on the chord, positive toward the north end.",
                    "shoreward_m_s": "TOWARD vector projected on the landward normal, positive toward the beach.",
                },
            },
            indent=2,
        )
        + "\n"
    )
    (derived / "quality-checks.json").write_text(
        json.dumps(checks, indent=2, ensure_ascii=False) + "\n"
    )
    payload = viewer_payload(series, site_map, barrier, snaps, checks, timeline)
    data = json.dumps(payload, allow_nan=False, separators=(",", ":"), ensure_ascii=False)
    html = TEMPLATE.read_text().replace("/*WEATHER_DATA*/null", data.replace("</", "<\\/"))
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(html)
    return payload


def main() -> None:
    payload = build()
    b = payload["barrier"]
    print(f"Main barrier chord {b['bearing_deg']}° true, seaward normal {b['seaward_normal_deg']}°")
    print(
        f"{len(payload['series'])} series, {len({r['snapshot'] for r in payload['snapshots']})} snapshots"
    )
    print(f"Wrote {REPORT} and {DERIVED}/")


if __name__ == "__main__":
    main()
