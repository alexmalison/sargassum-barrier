# Half-hour directional simulations

[Compare the records](../../../reports/loads.html) · [Check component loads](../../../reports/limits.html#directional) · [Open the strongest rope event in 3D](../../../reports/replay.html#c-43)

The [four SWAN spectra](../irregular/README.md) each drive three 30-minute calculations with the same phase and frequency seeds as the short runs. Every case uses the illustrative 100 m section, 25 m of rope and 10 m of chain per leg, 1.5 m/s shoreward current, 15 m/s wind and 20% blockage. The posts follow the local surface. The [freeboard calculation](../../../docs/freeboard.md) changes that assumption in separate regular-wave runs.

Eleven of the twelve records have a higher maximum rope tension after extending the observation from 3 to 30 minutes. **Sea C, seed 43** increases by 72.5% and changes controlling leg from O2 to O3. The [film](../../../reports/barrier.html) follows Sea D, seed 17, around its first-three-minute peak. That sample reaches 35.438 kN at 24 Hz, or 35.441 kN at 240 Hz. The same realization later reaches 40.47 kN at 26 min 21.37 s. Extending a short realization can matter much more than recording more frequently.

| Three.js clip | Rope, first 3 min | Rope, full 30 min | Peak rope leg | Anchor, full 30 min | Combined axial, full 30 min |
| --- | ---: | ---: | --- | ---: | ---: |
| [A 17](../../../reports/three.html?case=a-17) | 22.70 | 26.47 | O2 | 26.43 | 51.95 |
| [A 29](../../../reports/three.html?case=a-29) | 25.30 | 25.30 | O4 | 25.25 | 52.05 |
| [A 43](../../../reports/three.html?case=a-43) | 23.29 | 26.45 | O3 | 26.40 | 53.56 |
| [B 17](../../../reports/three.html?case=b-17) | 43.89 | 53.77 | O2 | 53.72 | 85.82 |
| [B 29](../../../reports/three.html?case=b-29) | 38.36 | 50.01 | O4 | 49.96 | 92.98 |
| [B 43](../../../reports/three.html?case=b-43) | 47.77 | 59.07 | O3 | 59.02 | 89.82 |
| [C 17](../../../reports/three.html?case=c-17) | 70.69 | 71.75 | O4 | 71.70 | 115.62 |
| [C 29](../../../reports/three.html?case=c-29) | 63.93 | 79.02 | O4 | 78.96 | 119.29 |
| [C 43](../../../reports/three.html?case=c-43) | 49.83 | 85.94 | O3 | 85.89 | 121.03 |
| [D 17](../../../reports/three.html?case=d-17) | 35.44 | 40.47 | O3 | 40.42 | 98.64 |
| [D 29](../../../reports/three.html?case=d-29) | 32.30 | 37.55 | O3 | 37.50 | 88.90 |
| [D 43](../../../reports/three.html?case=d-43) | 36.13 | 42.03 | O2 | 41.98 | 89.67 |

All loads in the table are independent maxima in kN at 240 Hz. The anchor resultant uses both components at the same instant on the same anchor. For C 43 the rope and anchor peaks occur at the same 240 Hz sample, 1,489.6292 s into the record.

All three C realizations and B 43 exceed the [hypothetical 58.84 kN anchor comparison](../../../docs/limits.md). The B 43 peak is only 0.18 kN above it, a difference of about 0.3%. These model inputs and the assumed anchor reference are too uncertain to infer damage from that difference. Three seeds per spectrum cannot establish failure probabilities, design loads or return periods. The spectra and waves are synthetic. The linear wave field has no local breaking or slamming model.

## What the files contain

- [summary.csv](summary.csv) has one row per realization. [c-43.csv](c-43.csv) illustrates the individual files. The first row covers all 1,800 seconds. The next ten cover consecutive 180 s windows. Peak times are absolute seconds after settling. Load windows share an endpoint. The fixed-probe statistics omit each final sample. Upcrossing heights span consecutive upward zero crossings.
- [c-43.components.csv](c-43.components.csv) illustrates the full-rate peak records. Each component has its own time and location. Horizontal and vertical forces at the instant of the peak resultant appear separately from the independent peak horizontal pull and peak uplift. The axial segment and the five attachment post indices start at zero.
- Each `.npz` contains 43,201 frames including both endpoints. Read `line_ids` and `fps` before indexing. The arrays contain the central fixed probe elevation in metres, eye tension, both anchor components, upper and lower bridle tensions, contact, combined longitudinal force, controlling segment and signed vertical post forces. Forces use newtons. The 24 Hz arrays may miss a peak between frames.
- [The 3D clips](../peaks/) contain 481 frames around each strongest **rope** pull. The [generator](../../../src/barrier/peaks.py) restarts the realization from the same initial state, compares the peak and checks the 24 Hz rope histories against the entire saved prefix up to the excerpt.

Run `just longrun 3`, then `just peaks 3` and `just screening` after a change to the directional simulations. `just loads` and `just replay` regenerate the respective offline viewers from existing results.
