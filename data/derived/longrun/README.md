# Half-hour directional simulations

[Compare the records](../../../reports/loads.html) · [Check component loads](../../../reports/limits.html#directional) · [Open the strongest rope event in 3D](../../../reports/replay.html#c-43)

The [four SWAN spectra](../irregular/README.md) each drive three 30-minute calculations with the same phase and frequency seeds as the short runs. Every case uses the illustrative 100 m section, 25 m of rope and 10 m of chain per leg, 1.5 m/s shoreward current, 15 m/s wind and 20% blockage. The posts follow the local surface. The [freeboard calculation](../../../docs/freeboard.md) changes that assumption in separate regular-wave runs.

All twelve records have a higher maximum rope tension after extending the observation from 3 to 30 minutes. **Sea C, seed 43** increases by 71.9% and changes controlling leg from O2 to O3. The [film](../../../reports/barrier.html) follows Sea D, seed 17, around its first-three-minute peak. That sample reaches 34.460 kN at 24 Hz, or 34.490 kN at 240 Hz. The same realization later reaches 39.38 kN at 28 min 58.28 s. Extending a short realization can matter much more than recording more frequently.

| Three.js clip | Rope, first 3 min | Rope, full 30 min | Peak rope leg | Anchor, full 30 min | Combined axial, full 30 min |
| --- | ---: | ---: | --- | ---: | ---: |
| [A 17](../../../reports/three.html?case=a-17) | 22.45 | 25.79 | O2 | 25.74 | 51.90 |
| [A 29](../../../reports/three.html?case=a-29) | 24.73 | 24.77 | O2 | 24.72 | 52.00 |
| [A 43](../../../reports/three.html?case=a-43) | 22.93 | 26.05 | O3 | 26.03 | 52.88 |
| [B 17](../../../reports/three.html?case=b-17) | 42.99 | 52.48 | O2 | 52.43 | 86.04 |
| [B 29](../../../reports/three.html?case=b-29) | 37.53 | 49.25 | O4 | 49.20 | 93.15 |
| [B 43](../../../reports/three.html?case=b-43) | 46.90 | 57.59 | O3 | 57.53 | 89.77 |
| [C 17](../../../reports/three.html?case=c-17) | 69.29 | 70.60 | O4 | 70.55 | 115.44 |
| [C 29](../../../reports/three.html?case=c-29) | 62.75 | 77.52 | O4 | 77.46 | 118.91 |
| [C 43](../../../reports/three.html?case=c-43) | 48.92 | 84.08 | O3 | 84.02 | 118.61 |
| [D 17](../../../reports/three.html?case=d-17) | 34.49 | 39.38 | O2 | 39.33 | 94.22 |
| [D 29](../../../reports/three.html?case=d-29) | 31.55 | 36.83 | O3 | 36.78 | 90.90 |
| [D 43](../../../reports/three.html?case=d-43) | 35.37 | 40.99 | O4 | 40.94 | 100.00 |

All loads in the table are independent maxima in kN at 240 Hz. The anchor resultant uses both components at the same instant on the same anchor. For C 43 the rope and anchor peaks occur at the same 240 Hz sample, 1,489.7583 s into the record.

All three C realizations exceed the [hypothetical 58.84 kN anchor comparison](../../../docs/limits.md). B 43 peaks 1.31 kN below it, about 2.2% short. It crossed by 0.18 kN under the earlier two-eye rigging. These model inputs and the assumed anchor reference are too uncertain to infer damage from that difference. Three seeds per spectrum cannot establish failure probabilities, design loads or return periods. The spectra and waves are synthetic. The linear wave field has no local breaking or slamming model.

## What the files contain

- [summary.csv](summary.csv) has one row per realization. [c-43.csv](c-43.csv) illustrates the individual files. The first row covers all 1,800 seconds. The next ten cover consecutive 180 s windows. Peak times are absolute seconds after settling. Load windows share an endpoint. The fixed-probe statistics omit each final sample. Upcrossing heights span consecutive upward zero crossings.
- [c-43.components.csv](c-43.components.csv) illustrates the full-rate peak records. Each component has its own time and location. Horizontal and vertical forces at the instant of the peak resultant appear separately from the independent peak horizontal pull and peak uplift. The axial segment and the five attachment post indices start at zero.
- Each `.npz` contains 43,201 frames including both endpoints. Read `line_ids` and `fps` before indexing. The arrays contain the central fixed probe elevation in metres, eye tension, both anchor components, upper and lower bridle tensions, contact, combined longitudinal force, controlling segment and signed vertical post forces. Forces use newtons. The 24 Hz arrays may miss a peak between frames.
- [The 3D clips](../peaks/) contain 481 frames around each strongest **rope** pull. The [generator](../../../src/barrier/peaks.py) restarts the realization from the same initial state, compares the peak and checks the 24 Hz rope histories against the entire saved prefix up to the excerpt.

Run `just longrun 3`, then `just peaks 3` and `just screening` after a change to the directional simulations. `just loads` and `just replay` regenerate the respective offline viewers from existing results.
