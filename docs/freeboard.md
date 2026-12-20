# When can the top edge go under?

[Play the vertical-motion study](../reports/freeboard.html) · [Inspect the 3D geometry](../reports/replay.html#heave-case1) · [Download all 81 cases](../data/derived/freeboard/sweep.csv)

The [baseline model](model.md) moves the screen up and down with the local water level, so its 0.50 m freeboard is fixed by construction. This experiment instead lets each upright post move vertically under buoyancy, weight, damping, longitudinal tension and the vertical forces from the two bridle branches. The mooring buoys retain their own motion. **A submerged top edge is a possible opening for sargassum.** This calculation does not track seaweed, model a tear or establish an operating limit.

## What changes the result?

With a regular 2 m wave every 5 s, 1.5 m/s shoreward current, 15 m/s shoreward wind and 20% blockage, the top edge reaches **0.144 m below the water** at about 13 m and 87 m along the reach, 4.004 s into the recorded interval. The centre stays at least 0.050 m above the surface. A gauge there alone would miss every dip.

Some part of the top is under water during 45.4% of the ten-second record. At the most extensive dip, 50.6 m of the 100 m reference length is submerged. The highest simulated anchor resultant is 32.20 kN. It occurs at O3 at 3.300 s, before the deepest dip. The surface-following calculation gives 29.37 kN.

| Change from this vertical-motion case | Minimum freeboard | Peak anchor resultant |
| --- | ---: | ---: |
| Reference, 25 m rope | −144 mm | 32.20 kN |
| 30 m rope in the installation sketch | +97 mm | 30.37 kN |
| Clean mesh | +163 mm | 22.07 kN |
| Increase gross screen flotation from 22.5 to 30 L/m | +80 mm | 31.42 kN |
| Reduce gross flotation to 15 L/m | −2,133 mm | 35.37 kN |
| Halve / double vertical damping | −331 / +15 mm | 32.47 / 31.81 kN |
| Shorten / lengthen both 1.25 m branches to 1.10 / 1.55 m | −149 / −130 mm | 32.17 / 32.03 kN |
| Move the lower eye from 0.40 m to 0.25 / 0.55 m below the float centre | −171 / −115 mm | 32.14 / 32.10 kN |

The 15 L/m run stays submerged across the whole reach. Its large excursion stretches the assumptions of a vertical screen with a simple restoring law. Treat it as a reason to measure flotation. The 30 m case changes the slack and the part of the seabed the screen can reach. A positive clearance in one short record gives no basis for changing the installation.

## First tested loss of clearance

Each [interval](../data/derived/freeboard/brackets.csv) runs from the last sample with positive minimum clearance to the first with zero or negative clearance, in order of increasing current magnitude. The negative sign indicates seaward flow. The links open the paired simulations. Select either current to see the corresponding motion and the full-rate history.

| Regular forcing | Rope | Current while clear → first dip | Minimum at first dip |
| --- | ---: | ---: | ---: |
| [No waves or wind](../reports/crossings/freeboard-no_waves.html) | 25 m | 1.9375 → 1.96875 m/s | −17 mm |
| [1 m waves](../reports/crossings/freeboard-one_metre.html) | 25 m | 1.75 → 1.78125 m/s | −19 mm |
| [2 m waves](../reports/crossings/freeboard-two_metres.html) | 25 m | 1.40625 → 1.4375 m/s | −21 mm |
| [2 m waves with the sketch length](../reports/crossings/freeboard-sketch_two_metres.html) | 30 m | 1.59375 → 1.625 m/s | −20 mm |
| [1 m waves and 60% blockage](../reports/crossings/freeboard-heavy_blockage.html) | 25 m | 1.3125 → 1.34375 m/s | −11 mm |
| [Seaward current without waves or wind](../reports/crossings/freeboard-reverse.html) | 25 m | −1.1875 → −1.21875 m/s | −11 mm |

Waves use a 5 s period and 15 m/s shoreward wind. Blockage is 20% unless indicated. Each rope joins 10 m of chain. There is only one inshore leg opposing seaward motion. Three rounds of bisection refine the first sampled interval on each path. The dips at the first sampled crossings are only 1 to 2 cm deep. The uncertain flotation and damping can easily change whether they occur.

## Calculation and evidence

Use `just freeboard 3` to rerun the sensitivity cases and current sweeps, `just crossings 3` for the paired replays and `just heave-blender` for the [Blender file](../models/free-heave.blend). `just clearance` rebuilds only the offline player. The [input file](../data/heave.json) records the assumed properties. The 7.3 kg/m mass is from the [catalogue](../data/README.md). The gross screen displacement of 22.5 L/m comes from an unverified spreadsheet summary. It is separate from the assigned 50 L of each dedicated mooring buoy. The upper branch runs from post top to buoy top. The lower branch runs from the foot to the bottom eye, where the rope to the chain also attaches. The sketch gives no bridle lengths or eye heights. The upper eye remains 0.22 m above the float centre in these runs.

The [vertical balance](../src/barrier/heave.py) uses immersion η − z, with local surface level η and the post's nominal waterline z, positive upward. Freeboard is z + 0.50 − η. Displaced mass increases linearly with immersion over an assumed 0.26 m range, clipped between zero and the mass of water in the full float volume. At zero immersion it balances the dry mass. Vertical drag uses relative vertical speed with 120 N·s/m² damping, reduced for a partly dry screen. Effective inertia is 30 kg/m. Horizontal drag follows the instantaneous wet, blocked and exposed heights. The net remains upright throughout. Pitch, roll, water carried by seaweed, overtopping impacts and the real float immersion curve are unresolved.

After 80 s of settling, the [sweep](../src/barrier/freeboard.py) samples every metre at 240 Hz including the last instant. Wet length uses a linear crossing within each segment. Time fractions exclude the duplicated end of the last time interval. [The numerical archive](../data/derived/freeboard/case1.npz) contains 2,401 samples at 101 stations and the matching forces. [The 3D frames](../data/derived/freeboard/case1.json) use 24 Hz. Halving the time steps changed the minimum by 0.31 mm. Extending settling to 120 s changed it by 0.09 mm. A 0.5 m grid with 480 Hz coupling changed it by 1.09 mm. These checks cover one case. The much larger response to flotation and rope length makes both useful field measurements.
