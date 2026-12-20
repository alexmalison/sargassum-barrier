# From SWAN spectra to mooring motion

The [cross-shore transect](../transect/README.md) supplies four **assumed** local boundary spectra. For each one, the [generator](../../../src/barrier/irregular.py) asks SWAN for the directional variance density at the barrier, 356 m from the seaward data limit, in 7.1 m depth. Only the sand-friction run supplies the mooring simulations. The rough-bed run is a separate wave comparison. These states do not reconstruct measured storms.

| State | Boundary Hs / Tp | SWAN Hs at barrier | Integrated Hs | First 180 s peak top tensions, seeds 17 / 29 / 43 |
| --- | ---: | ---: | ---: | ---: |
| A | 1 m / 6 s | 0.960 m | 0.960 m | 22.70 / 25.30 / 23.29 kN |
| B | 2 m / 8 s | 2.031 m | 2.031 m | 43.89 / 38.36 / 47.77 kN |
| C | 3 m / 10 s | 3.178 m | 3.178 m | 70.69 / 63.93 / 49.83 kN |
| D | 2 m / 5 s | 1.892 m | 1.891 m | 35.44 / 32.29 / 36.13 kN |

The peaks are sampled across the six ropes at their lower buoy eyes at 24 Hz. Compare the [30-minute results](../longrun/README.md) for the same phases with peaks also evaluated at 240 Hz. Three seeds show sensitivity to realization. They give no return period, uncertainty bound or rating. The regular Case 1 uses a single wave of prescribed height directly at the screen. Its peak comes from a different exposure and duration.

## Calculation

1. Read one [stationary SPEC2D file](https://swanmodel.sourceforge.io/online_doc/swanuse/node50.html) per state. Each contains 32 log-spaced absolute frequency centres (0.05–1 Hz) and 72 Cartesian directions. Recover the exact geometric grid from its endpoints after checking the rounded centres. The units are m²/Hz/degree.
2. Multiply density by frequency width and 5° to obtain bin variance q. The edge widths use the next geometric neighbours beyond the grid. Compute Hs = 4√Σq. This matches SWAN's tabulated Hs within 0.07% for the archived runs. The generator rejects differences over 0.5%.
3. Retain each nonzero bin with amplitude √(2q). Draw one frequency uniformly inside its bin and one phase uniformly on [0, 2π) using the recorded seed. This preserves bin energy and avoids locking all directions to a common frequency. The peak period column refers to the most energetic frequency density bin before jitter.
4. Evaluate the [component sum](../../../src/barrier/spectrum.py) at the moving screen and the six buoy positions. SWAN direction 0° travels shoreward. In the boom frame kx = −k sin θ and ky = k cos θ. Each phase is kx(x − 50 m) + ky y − ωt + φ. Only the Y orbital velocity enters drag. Use the same 1.5 m/s shoreward current, 15 m/s wind and 20% loading in all twelve runs.
5. Discard the warm-up and record 4,321 samples including both endpoints. For the diagnostic 4σ, crest and trough use a fixed probe at (50, 0) over [0, 180 s). These finite records can differ substantially from the spectral Hs. The probe does not move with the screen.

## Archive

- [spectra.csv](spectra.csv) and [swan/](swan/) hold the integrated checks, input decks, bottom and original spectral files. [summary.csv](summary.csv) gives 12 realizations.
- [loads/](loads/) holds per-frame signed whole-screen drag, maximum segment axial force, maximum absolute Y displacement, tension magnitudes at each buoy eye and anchor, loads in both branches at each buoy, and the unilateral contact forces. Column names carry SI units. The largest simultaneous force on a group of anchors cannot be obtained by summing independent maxima.
- [replay.json](replay.json) stores a 20 s excerpt of D, seed 17, with all 101 screen nodes and six moorings. Its first frame starts 115.458333 s into the recording. Subtracting ω times the time offset from each phase preserves the sea surface. The O3 peak of 35.4381 kN occurs 10 s into the excerpt. The [Blender scene](../../../models/irregular.blend) and [interactive replay](../../../reports/replay.html) use the same excerpt. At 240 Hz the [first 180 s window](../longrun/d-17.csv) peaks at 35.44068 kN at 125.470833 s.
- [rig.json](rig.json) contains the preceding 6 s, starting at 109.458333 s. Its inclusive endpoint matches the start of the waterline shot. Both are used in the [combined film](../../../reports/barrier.html). The line labels and simulated branches come from the same samples as the rendered motion.

Recompute with `just transect` followed by `just irregular 3` and `just waves`. The optional worker count sets concurrent simulations. Use `just irregular-blender` and `just movie-irregular` to update the baked scene and the film. Rebuild the 30-minute runs before using `just combined` after a change in the numerical model. See the [model notes](../../../docs/model.md) before interpreting forces. The long, high waves strain linear shallow-water assumptions. Full wave-following heave and the absence of current in the wave transformation are particularly important limitations.
