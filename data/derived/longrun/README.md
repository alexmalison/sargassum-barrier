# Half-hour directional simulations

[Compare the records](../../../reports/loads.html) · [Check component loads](../../../reports/limits.html#directional) · [Open the strongest rope event in 3D](../../../reports/replay.html#c-43)

The [four SWAN spectra](../irregular/README.md) each drive three 30-minute calculations with the same phase and frequency seeds as the short runs. Every case uses the illustrative 100 m section, 25 m of rope and 10 m of chain per leg, 1.5 m/s shoreward current, 15 m/s wind and 20% blockage. The posts follow the local surface. The [freeboard calculation](../../../docs/freeboard.md) changes that assumption in separate regular-wave runs.

All twelve records have a higher maximum rope tension after extending the observation from 3 to 30 minutes. **Sea C, seed 43** increases by 73.4% and changes controlling leg from O2 to O3. The [film](../../../reports/barrier.html) follows Sea D, seed 17, around its first-three-minute peak. That sample reaches 36.293 kN at 24 Hz, or 36.341 kN at 240 Hz. The same realization later reaches 41.39 kN at 26 min 21.41 s. Extending a short realization can matter much more than recording more frequently.

| Three.js clip | Rope, first 3 min | Rope, full 30 min | Peak rope leg | Anchor, full 30 min | Combined axial, full 30 min |
| --- | ---: | ---: | --- | ---: | ---: |
| [A 17](../../../reports/three.html?case=a-17) | 23.15 | 26.73 | O2 | 26.68 | 52.93 |
| [A 29](../../../reports/three.html?case=a-29) | 25.62 | 25.65 | O2 | 25.60 | 52.58 |
| [A 43](../../../reports/three.html?case=a-43) | 23.75 | 27.09 | O3 | 27.08 | 53.49 |
| [B 17](../../../reports/three.html?case=b-17) | 44.97 | 55.39 | O2 | 55.33 | 87.61 |
| [B 29](../../../reports/three.html?case=b-29) | 38.92 | 51.82 | O4 | 51.76 | 94.83 |
| [B 43](../../../reports/three.html?case=b-43) | 49.43 | 60.71 | O3 | 60.65 | 91.64 |
| [C 17](../../../reports/three.html?case=c-17) | 72.99 | 74.62 | O4 | 74.56 | 117.31 |
| [C 29](../../../reports/three.html?case=c-29) | 65.92 | 81.89 | O4 | 81.82 | 120.89 |
| [C 43](../../../reports/three.html?case=c-43) | 51.32 | 89.00 | O3 | 88.94 | 122.87 |
| [D 17](../../../reports/three.html?case=d-17) | 36.34 | 41.39 | O3 | 41.34 | 96.96 |
| [D 29](../../../reports/three.html?case=d-29) | 33.25 | 38.72 | O3 | 38.67 | 89.14 |
| [D 43](../../../reports/three.html?case=d-43) | 37.12 | 43.22 | O2 | 43.16 | 99.44 |

All loads in the table are independent maxima in kN at 240 Hz. The anchor resultant uses both components at the same instant on the same anchor. For C 43 the rope peak occurs 1,489.6208 s and the anchor peak 1,489.6250 s into the record.

All three C realizations and B 43 exceed the [hypothetical 58.84 kN anchor comparison](../../../docs/limits.md). B 43 passes it by 1.81 kN. These model inputs and the assumed anchor reference are too uncertain to infer damage from that difference. Three seeds per spectrum cannot establish failure probabilities, design loads or return periods. The spectra and waves are synthetic. The linear wave field has no local breaking or slamming model.

## What the files contain

- [summary.csv](summary.csv) has one row per realization. [c-43.csv](c-43.csv) illustrates the individual files. The first row covers all 1,800 seconds. The next ten cover consecutive 180 s windows. Peak times are absolute seconds after settling. Load windows share an endpoint. The fixed-probe statistics omit each final sample. Upcrossing heights span consecutive upward zero crossings.
- [c-43.components.csv](c-43.components.csv) illustrates the full-rate peak records. Each component has its own time and location. Horizontal and vertical forces at the instant of the peak resultant appear separately from the independent peak horizontal pull and peak uplift. The axial segment and the five attachment post indices start at zero.
- Each `.npz` contains 43,201 frames including both endpoints. Read `line_ids` and `fps` before indexing. The arrays contain the central fixed probe elevation in metres, eye tension, both anchor components, upper and lower bridle tensions, contact, combined longitudinal force, controlling segment and signed vertical post forces. Forces use newtons. The 24 Hz arrays may miss a peak between frames.
- [The 3D clips](../peaks/) contain 481 frames around each strongest **rope** pull. The [generator](../../../src/barrier/peaks.py) restarts the realization from the same initial state, compares the peak and checks the 24 Hz rope histories against the entire saved prefix up to the excerpt.

Run `just longrun 3`, then `just peaks 3` and `just screening` after a change to the directional simulations. `just loads` and `just replay` regenerate the respective offline viewers from existing results.
