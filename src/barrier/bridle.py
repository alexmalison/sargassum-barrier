"""Six upright buoy assemblies with independent surge/heave and two tension-only ties."""

import numpy as np

from .mooring import IDS, SIDE, STATIONS, initial_eyes


def immersed_fraction(surface_above_center: np.ndarray, ring_height: float) -> np.ndarray:
    """Sum the submerged cap volumes for two equal, stacked oblate floats."""
    lower = np.clip(1.0 + surface_above_center / ring_height, 0.0, 1.0)
    upper = np.clip(surface_above_center / ring_height, 0.0, 1.0)
    return (lower**2 * (3 - 2 * lower) + upper**2 * (3 - 2 * upper)) / 2


class Bridles:
    def __init__(self, cfg: dict, step: int):
        self.cfg = cfg["bridle"]
        self.rho = cfg["seawater_kg_m3"]
        self.g = cfg["g_m_s2"]
        self.eye = initial_eyes(cfg)
        self.velocity = np.zeros_like(self.eye)
        self.station = np.array(STATIONS) * step
        self.attached_z = np.array([cfg["freeboard_m"], -cfg["draft_m"]])
        self.span = self.cfg["eye_above_center_m"] + self.cfg["eye_below_center_m"]
        self.post_relative_to_eye = self.attached_z - np.array([self.span, 0.0])
        self.tension = np.zeros((len(IDS), 2))
        self.force = np.zeros_like(self.eye)
        self.contact = np.zeros(len(IDS))
        self.immersion = np.zeros(len(IDS))

    def react(self, y: np.ndarray, z: np.ndarray, v: np.ndarray, vz: np.ndarray) -> np.ndarray:
        """Return the net force applied at each post by the two ties and any contact."""
        c = self.cfg
        dy = self.eye[:, 1] - y[self.station]
        dz = self.eye[:, 2, None] - z[self.station, None] - self.post_relative_to_eye
        dv = self.velocity[:, 1] - v[self.station]
        dvz = self.velocity[:, 2] - vz[self.station]
        length = np.hypot(dy[:, None], dz)
        rate = ((dy * dv)[:, None] + dz * dvz[:, None]) / length
        stretch = length - c["length_m"]
        self.tension = np.where(
            stretch > 0,
            np.maximum(0.0, c["ea_N"] * stretch / c["length_m"] + c["damping_Ns_m"] * rate),
            0.0,
        )
        per_m = self.tension / length
        # The upright buoy may come alongside a post on the slack side.
        penetration = c["post_clearance_m"] - SIDE * dy
        self.contact = np.where(
            penetration > 0,
            np.maximum(
                0.0,
                c["contact_stiffness_N_m"] * penetration - c["contact_damping_Ns_m"] * SIDE * dv,
            ),
            0.0,
        )
        self.force[:, 1] = dy * per_m.sum(axis=1) - SIDE * self.contact
        self.force[:, 2] = (dz * per_m).sum(axis=1)
        posts = self.force[:5].copy()
        posts[STATIONS[-1]] += self.force[-1]
        return posts

    def advance(
        self,
        mooring: np.ndarray,
        surface: np.ndarray,
        water_speed: np.ndarray,
        vertical_speed: np.ndarray,
        dt: float,
    ) -> np.ndarray:
        """Kick then drift the buoy. The bridle reaction on the buoy opposes that on the post."""
        c = self.cfg
        self.immersion = immersed_fraction(
            surface - self.eye[:, 2] - c["eye_below_center_m"], c["float_height_m"]
        )
        delta_y = water_speed - self.velocity[:, 1]
        delta_z = vertical_speed - self.velocity[:, 2]
        area = c["float_diameter_m"] * 2 * c["float_height_m"]
        drag = 0.5 * self.rho * c["cd"] * area * self.immersion * np.hypot(delta_y, delta_z)
        lift = self.g * (self.rho * c["float_volume_m3"] * self.immersion - c["dry_mass_kg"])
        scale = dt / (c["dry_mass_kg"] + c["added_mass_kg"])
        self.velocity[:, 1] += scale * (mooring[:, 1] - self.force[:, 1] + drag * delta_y)
        self.velocity[:, 2] += scale * (mooring[:, 2] - self.force[:, 2] + drag * delta_z + lift)
        return self.eye + dt * self.velocity

    def annotate(self, lines: list[dict], boom: np.ndarray, surface: np.ndarray):
        c = self.cfg
        immersion = immersed_fraction(
            surface - self.eye[:, 2] - c["eye_below_center_m"], c["float_height_m"]
        )
        for i, line in enumerate(lines):
            eye = line["nodes"][-1]
            if np.max(np.abs(self.eye[i] - eye)) > 0.00051:
                raise ValueError("Mooring endpoint and buoy eye diverged")
            x, y, z = boom[self.station[i]]
            line["buoy_center"] = [*eye[:2], round(eye[2] + c["eye_below_center_m"], 3)]
            line["immersed_fraction"] = round(float(immersion[i]), 4)
            line["buoy_surface_z_m"] = round(float(surface[i]), 4)
            line["contact_N"] = round(float(self.contact[i]), 1)
            for j, key in enumerate(("bridle_upper", "bridle_lower")):
                post = [float(x), float(y), round(float(z + self.attached_z[j]), 3)]
                fitting = [*eye[:2], round(eye[2] + self.span, 3)] if j == 0 else eye
                line[key] = [post, fitting]
                line[key + "_N"] = round(float(self.tension[i, j]), 1)
