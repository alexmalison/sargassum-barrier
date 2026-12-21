# When can the top edge go under?

[Play the vertical-motion study](../reports/freeboard.html) · [Inspect the 3D geometry](../reports/replay.html#heave-case1) · [Download all 81 cases](../data/derived/freeboard/sweep.csv)

The [baseline model](model.md) moves the screen up and down with the local water level, so its 0.50 m freeboard is fixed by construction. This experiment instead lets each upright post move vertically under buoyancy, weight, damping, longitudinal tension and the vertical forces from the two bridle branches. The mooring buoys retain their own motion. **A submerged top edge is a possible opening for sargassum.** This calculation does not track seaweed, model a tear or establish an operating limit.

## What changes the result?

With a regular 2 m wave every 5 s, 1.5 m/s shoreward current, 15 m/s shoreward wind and 20% blockage, the top edge reaches **0.241 m below the water** at about 13 m and 87 m along the reach, 4.171 s into the recorded interval. The centre dips to 0.077 m below the surface, so a gauge there would see only part of the loss of clearance.

Some part of the top is under water during 65.2% of the ten-second record. At the most extensive dip, the whole 100 m reference length is submerged. The highest simulated anchor resultant is 32.10 kN. It occurs at O3 at 3.408 s, before the deepest dip. The surface-following calculation gives 28.89 kN. With both bridles on the eye below the buoy, the upper branch, which carries most of the bridle load, now pulls the post top down toward an eye about 0.4 m below the water instead of running almost level to an eye above the floats. That deepens the dips compared with the earlier two-eye rigging (−144 mm, 45.4% of the record).

| Change from this vertical-motion case | Minimum freeboard | Peak anchor resultant |
| --- | ---: | ---: |
| Reference, 25 m rope | −241 mm | 32.10 kN |
| 30 m rope in the installation sketch | +22 mm | 30.16 kN |
| Clean mesh | +131 mm | 21.82 kN |
| Increase gross screen flotation from 22.5 to 30 L/m | +40 mm | 31.03 kN |
| Reduce gross flotation to 15 L/m | −2,423 mm | 35.00 kN |
| Halve / double vertical damping | −455 / −59 mm | 32.26 / 31.64 kN |
| Shorten / lengthen both 2 m branches to 1.75 / 2.25 m | −244 / −240 mm | 32.24 / 31.96 kN |
| Move the shared eye from 0.40 m to 0.25 / 0.55 m below the float centre | −234 / −297 mm | 32.15 / 32.06 kN |

The 15 L/m run stays submerged across the whole reach. Its large excursion stretches the assumptions of a vertical screen with a simple restoring law. Treat it as a reason to measure flotation. The 30 m case changes the slack and the part of the seabed the screen can reach. A positive clearance in one short record gives no basis for changing the installation.

## First tested loss of clearance

Each [interval](../data/derived/freeboard/brackets.csv) runs from the last sample with positive minimum clearance to the first with zero or negative clearance, in order of increasing current magnitude. The negative sign indicates seaward flow. The links open the paired simulations. Select either current to see the corresponding motion and the full-rate history.

| Regular forcing | Rope | Current while clear → first dip | Minimum at first dip |
| --- | ---: | ---: | ---: |
| [No waves or wind](../reports/crossings/freeboard-no_waves.html) | 25 m | 1.875 → 1.90625 m/s | −5 mm |
| [1 m waves](../reports/crossings/freeboard-one_metre.html) | 25 m | 1.6875 → 1.71875 m/s | −16 mm |
| [2 m waves](../reports/crossings/freeboard-two_metres.html) | 25 m | 1.34375 → 1.375 m/s | −27 mm |
| [2 m waves with the sketch length](../reports/crossings/freeboard-sketch_two_metres.html) | 30 m | 1.5 → 1.53125 m/s | −20 mm |
| [1 m waves and 60% blockage](../reports/crossings/freeboard-heavy_blockage.html) | 25 m | 1.28125 → 1.3125 m/s | −29 mm |
| [Seaward current without waves or wind](../reports/crossings/freeboard-reverse.html) | 25 m | −1.125 → −1.15625 m/s | −3 mm |

Waves use a 5 s period and 15 m/s shoreward wind. Blockage is 20% unless indicated. Each rope joins 10 m of chain. There is only one inshore leg opposing seaward motion. Three rounds of bisection refine the first sampled interval on each path. The dips at the first sampled crossings are less than 3 cm deep. The uncertain flotation and damping can easily change whether they occur.

## Calculation and evidence

Use `just freeboard 3` to rerun the sensitivity cases and current sweeps, `just crossings 3` for the paired replays and `just heave-blender` for the [Blender file](../models/free-heave.blend). `just clearance` rebuilds only the offline player. The [input file](../data/heave.json) records the assumed properties. The 7.3 kg/m mass is from the [catalogue](../data/README.md). The gross screen displacement of 22.5 L/m comes from an unverified spreadsheet summary. It is separate from the assigned 50 L of each dedicated mooring buoy. The upper branch runs from the post top and the lower branch from the foot to the same eye below the buoy floats, where the rope to the chain also attaches. Both branches are 2 m, as the owner specified. The sketch gives no eye height. The eye sits 0.40 m below the float centre in these runs.

The [vertical balance](../src/barrier/heave.py) uses immersion η − z, with local surface level η and the post's nominal waterline z, positive upward. Freeboard is z + 0.50 − η. Displaced mass increases linearly with immersion over an assumed 0.26 m range, clipped between zero and the mass of water in the full float volume. At zero immersion it balances the dry mass. Vertical drag uses relative vertical speed with 120 N·s/m² damping, reduced for a partly dry screen. Effective inertia is 30 kg/m. Horizontal drag follows the instantaneous wet, blocked and exposed heights. The net remains upright throughout. Pitch, roll, water carried by seaweed, overtopping impacts and the real float immersion curve are unresolved.

After 80 s of settling, the [sweep](../src/barrier/freeboard.py) samples every metre at 240 Hz including the last instant. Wet length uses a linear crossing within each segment. Time fractions exclude the duplicated end of the last time interval. [The numerical archive](../data/derived/freeboard/case1.npz) contains 2,401 samples at 101 stations and the matching forces. [The 3D frames](../data/derived/freeboard/case1.json) use 24 Hz. Halving the time steps changed the minimum by 0.31 mm. Extending settling to 120 s changed it by 0.02 mm. A 0.5 m grid with 480 Hz coupling changed it by 3.29 mm. These checks cover one case. The much larger response to flotation and rope length makes both useful field measurements.
