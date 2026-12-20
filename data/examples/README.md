# Compare weather cases

Run the [example CSV](weather-cases.csv) from the project root.

```sh
direnv exec . python -m barrier.scenarios data/examples/weather-cases.csv
```

For a private comparison, copy the CSV to `data/incoming/my-weather.csv`, edit it, and substitute that path in the command. Both `data/incoming/` and the results under `build/scenarios/` are ignored by Git. The runner works locally. The replay embeds the case names, inputs and results, so review it before sharing.

## Inputs

Use UTF-8, comma separators and a decimal point. Keep all six headings. Each row is an independent run. All numeric values must be finite.

| Column | Meaning |
| --- | --- |
| `name` | Unique label starting with a letter or digit. Quote labels containing commas. |
| `wave_height_m` | Local crest-to-trough height of a single regular wave travelling shoreward. Use 0 for no waves. |
| `wave_period_s` | Seconds per cycle. Supply a positive period even for zero height. |
| `current_mps` | Uniform water velocity normal to the barrier, in m/s. Positive is shoreward and negative is seaward. |
| `wind_mps` | Wind velocity in m/s with the same sign convention. |
| `blocked_fraction` | Fraction of the submerged screen depth treated as blocked, from 0 to 1. Use 0.2 for 20%. |

The runner checks every row before starting. Up to four cases run in parallel by default. Add `--jobs 1` to run sequentially.

## Results

Each invocation prints a fresh output directory. Times start after an 80 s warmup. By default each case records 10 s. Use `--duration 60` for a longer record. Choose enough whole seconds to capture multiple cycles of the longest wave. Maxima cover only the selected interval. Long records increase file size and browser memory use.

- Open `replay.html` in a browser and use **Scenario** to switch cases. **Case peak** jumps to the largest mooring rope tension at a buoy eye across six moorings in the 24 Hz replay. Colors rescale per case. Use the numerical values for comparisons.
- In `summary.csv`, `peak_top_240hz_*` gives the largest mooring rope tension at a buoy eye in newtons, its line and time across all six moorings at every screen integration step. The `24hz` columns use exported frames with forces rounded to 0.1 N. Peaks between frames and ties can give different times or lines. Anchor tension, upper and lower bridle tension, combined longitudinal net tension and maximum transverse offset are reported at 24 Hz. These peaks can occur on different lines and at different times.
- `cases/case-001.json` corresponds to the first input row. Each JSON contains the model inputs, geometry, replay frames and a full `top_trace`. Row `i` of `tension_N` is at `i / hz` seconds in `line_ids` order, starting at row zero. The matching `.log` contains MoorDyn diagnostics.

This uncalibrated 100 m pilot uses [assumed stations and rigging](../illustrative-reach.json), uniform depth and prescribed vertical motion. Wind and water drag act directly on the screen. Six mooring buoys also respond to water drag and lift. Each has two tension-only ties to a post and a separate rope to its chain and anchor. Waves and current are omitted from the submerged line elements. Enter conditions at the barrier. The runner omits offshore transformation, irregular waves and alongshore forcing. These comparisons cannot predict site loads or establish safe working limits.

## Make a Blender animation

Use the JSON for the desired row, replacing the example directory with the one printed by the command.

```sh
direnv exec . just custom-waterline build/scenarios/RUN_FOLDER/cases/case-001.json
```

The command builds a self-contained 24 fps regular-wave animation, checks every frame against the numerical samples and prints the new model path. Each run gets a new folder under `build/custom-waterline/`. The scene opens at the highest sampled buoy-eye rope tension across the six lines. The camera follows the centre of the reach even when another line peaks. Decorative Sargassum is omitted for zero blockage. For faster iteration, set `BARRIER_PREVIEW=1` for a lower-cost still or `BARRIER_PREVIEW=0` to skip the still.
