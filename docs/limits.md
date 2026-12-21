# Load comparisons along ten weather paths

[Explore all cases](../reports/limits.html) · [See the rigging](../reports/cutaway.png) · [Compare freeboard](freeboard.md)

Six paths reach the assumed anchor load below the estimated wave-breaking height. A seventh crosses only beyond that estimate. No path reaches the combined catalogue strength of the longitudinal ropes. **The search locates simulated load crossings. It cannot establish the weather that will damage the installed barrier.** All results depend on the [illustrative 100 m reach](model.md). The search keeps the anchors fixed. [A separate what-if](#if-an-anchor-lets-go) releases each anchor at the comparison load. Nothing else can break.

## What the reference loads mean

| Component | Comparison load | Evidence and interpretation |
| --- | ---: | --- |
| Any one anchor | 6 metric tons-force = 58.8399 kN | An earlier unverified spreadsheet summary mentions “estimated 6 tons” for a 10 in × ¾ in stainless wedge anchor in limestone. The [input record](../data/barrier-inputs.json) contains no test, loading direction, definition of working or ultimate load, or unit convention. This is a hypothetical value applied to the magnitude of simultaneous horizontal and vertical anchor forces. |
| Both longitudinal ropes together | 16 metric tons-force = 156.9064 kN | The [Okeanis SP_01.1 sheet](https://www.hmbsargassumproject.com/_files/ugd/fd8bb9_9fdc9390262d4241ad8267faa61b8c91.pdf) lists 16 Tn total breaking strength, 8 Tn per longitudinal rope. The model uses one combined axial member. The division between the actual ropes is unknown. An unequal split can place one rope under greater load. |

The conversion assumes 9.80665 kN per metric ton-force. Neither value rates a bridle, mooring rope, buoy, connector or chain. The viewer leaves those comparisons blank until the reader supplies a value.

## Anchor resultant against 58.84 kN

Case 1 has a regular 2 m wave with a 5 s period, shoreward 1.5 m/s current and 15 m/s wind, and 20% blockage. It gives 28.89 kN at O3 with coincident components of 28.32 kN horizontally and 5.71 kN vertically. Except where indicated, other conditions remain at Case 1. In the last column H and V are the two components at the upper endpoint. Negative current runs seaward.

| Test | Last below → first at or above | Resultant, kN | Leg | H / V, kN | Interpretation |
| --- | --- | ---: | --- | --- | --- |
| [Shoreward current](../reports/crossings/anchor-current.html) | 2.5625 → 2.625 m/s | 58.03 → 60.07 | O3 | 58.99 / 11.35 | Peak screen offset 21.5 m |
| [Seaward current alone](../reports/crossings/anchor-reverse_current.html) | −1.625 → −1.6875 m/s | 58.04 → 62.58 | I1 | 61.58 / 11.14 | No wind or waves. Offset 31.8 m exceeds the 20 m offshore anchor alignment. |
| [Seaward current with waves and wind](../reports/crossings/anchor-opposing_current.html) | −1.375 → −1.4375 m/s | 55.50 → 59.73 | I1 | 58.99 / 9.40 | Offset 29.6 m. The load initially falls as the flow reverses. |
| [Wave height at 8 s](../reports/crossings/anchor-height_T8.html) | 3.9375 → 4 m | 58.13 → 59.04 | O3 | 57.65 / 12.73 | Below the 5.42 m breaking estimate. An Ursell number of 42.7 indicates large nonlinear effects are possible. |
| [Wave height at 5 s](../reports/crossings/anchor-height_T5.html) | 4.4375 → 4.5 m | 58.26 → 59.19 | O3 | 57.88 / 12.36 | **Both points exceed the 4.16 m breaking estimate.** At 4 m, the largest tested height below it, the peak was 51.79 kN. |
| [Combined, 20% blocked](../reports/crossings/anchor-combined.html) | ×1.4125 → ×1.43125 | 57.59 → 59.12 | O3 | 57.93 / 11.80 | 2.86 m wave at 5.98 s, 2.15 m/s current, 21.5 m/s wind |
| [Combined, 60% blocked](../reports/crossings/anchor-combined_blocked.html) | ×1.15 → ×1.175 | 58.19 → 60.73 | O3 | 59.62 / 11.58 | 2.35 m wave at 5.42 s, 1.7625 m/s current, 17.625 m/s wind |
| Period from 3.5 to 12 s, height 2 m | Below throughout | max 35.35 | O3 | — | Largest at 12 s. Longer periods at this depth deserve a nonlinear wave treatment. |
| Wind from 15 to 40 m/s | Below throughout | max 32.01 | O3 | — | Wind acts on the exposed 0.5 m of screen independently of wave growth. |
| Blockage from 20 to 100% | Below throughout | max 57.62 | O3 | — | Within 2.1% of the comparison at full blockage. Physical uncertainty is much larger. |

Only one inshore leg resists seaward motion in this reach. The two seaward thresholds are especially sensitive to the assumed geometry. The anchor feels upward pull at each upper endpoint. Local rock resistance under the combined load, chain touchdown and actual load sharing need field verification.

## Combined longitudinal force

The largest combined force was 130.69 kN, about 83% of the 156.91 kN comparison, at scale 1.8 on the 20% blocked path. That point has a 3.6 m wave every 6.71 s, current of 2.7 m/s and wind of 27 m/s. The highest seaward-current case with waves gives 127.02 kN. Case 1 gives 56.31 kN.

[The other comparison loads](../reports/limits.html#scan) use the same points. In particular, 78.4532 kN represents one rope's catalogue strength under an extreme assumption that it takes the entire combined force. That comparison is first crossed between 2 and 2.25 m/s of shoreward current, 60% and 80% blockage, or 3 and 3.5 m of regular wave height at either test period. All 100 results are available in [levels.csv](../data/derived/limits/levels.csv).

## If an anchor lets go

[Watch the shoreward-current sequence](../reports/three.html?case=release-current) · [Compare all ten](../reports/limits.html#release)

`just failure` repeats the seven regular-wave crossings and the three half-hour seas that reached 58.84 kN, with one added rule. When the resultant at a bed fitting reaches that load, MoorDyn detaches the chain and the calculation continues with the loose end. **The release load is the same unverified estimate. These runs show how the modelled reach sheds load after a release. They cannot say when or whether an installed anchor lets go.**

| Replay | Releases, seconds into the clip | Outcome in the clip | Peak net tension, kN |
| --- | --- | --- | ---: |
| [Shoreward current, 2.625 m/s](../reports/three.html?case=release-current) | O3 3.32 · O2, O4 7.75 · O1, O5 13.21 · I1 28.52 | All six | 137.97 |
| [8 s waves, 4 m](../reports/three.html?case=release-height_T8) | O3 3.23 · O2, O4 10.78 · O1, O5 35.58 · I1 56.20 | All six | 139.10 |
| [5 s waves, 4.5 m](../reports/three.html?case=release-height_T5) | O3 8.41 · O2, O4 13.18 · O1, O5 27.73 · I1 44.30 | All six. **Beyond the breaking estimate.** | 145.65 |
| [Combined, 20% blocked, ×1.43125](../reports/three.html?case=release-combined) | O3 3.31 · O2, O4 8.79 · O1, O5 20.25 · I1 37.76 | All six | 137.79 |
| [Combined, 60% blocked, ×1.175](../reports/three.html?case=release-combined_blocked) | O3 3.25 · O2, O4 3.38 · O1, O5 13.57 · I1 35.09 | All six | 136.33 |
| [Seaward current alone, −1.6875 m/s](../reports/three.html?case=release-reverse_current) | I1 2.00 | The five offshore legs catch the reach about 57 m seaward at up to 15.7 kN each | 89.19 |
| [Seaward current with waves and wind, −1.4375 m/s](../reports/three.html?case=release-opposing_current) | I1 5.12 | The five offshore legs catch it at up to 22.3 kN each | 86.20 |
| [Sea C, seed 17](../reports/three.html?case=release-c-17), from 9 s | O3 4.17 · O2 4.36 · O4 4.91 · O1 15.34 · O5 34.77 · I1 58.37 | All six | 139.33 |
| [Sea C, seed 29](../reports/three.html?case=release-c-29), from 106 s | O3 4.75 | The other five hold for 45 s. O4 reaches 57.0 kN. | 94.49 |
| [Sea C, seed 43](../reports/three.html?case=release-c-43), from 268 s | O4 4.24 · O3 24.92 · O2 43.39 | O1, O5 and I1 hold for 17 s. O5 reaches 44.9 kN. | 119.26 |

In all five shoreward regular cases the first release starts a sequence. The centre leg goes first, then its two neighbours, then the two end legs. The reach drifts shoreward until the single inshore leg comes taut and that anchor releases too. The screen ends 70 to 79 m from its line. During the sequence the net tension reaches 136 to 146 kN, 87 to 93% of the 156.91 kN comparison for both longitudinal ropes. The largest value with fixed anchors was 130.69 kN. With a seaward current only the inshore anchor releases. The reach swings about 57 m seaward before the five offshore legs take the load. The irregular seas range from one release to all six. Sea B, seed 43 released O3 under the earlier two-eye rigging. With both bridles on the lower eye its half-hour peak stays below the release load, so it is no longer replayed. A clip follows at most 60 s, so later releases in a half-hour record are not counted.

- The rule is checked at 240 Hz. It is armed 2 s into a regular-wave recording and from the start of a half-hour record. The steady seaward current already holds 62.58 kN when the rule is armed, so I1 releases at once. Every other release is within 0.13% of the load.
- All six anchors use the same value, and a release is instant and complete. Identical legs under symmetric forcing therefore release in pairs. Real fittings differ, can drag and can weaken under repeated loading.
- The two ends of the 100 m reach are free. Neighbouring sections neither restrain a drifting reach nor inherit its load. The bottom is flat at 7.1 m with no reef, shoal or shore to ground on.
- A loose chain slides without seabed friction. Its submerged weight is about 0.3 kN, small beside the loads here.
- Ropes, bridles, the net, buoys and connectors cannot break. [Colour by load](interactive.md#colour-by-load) shows how close each one comes to a load the reader enters. The [files](../data/derived/failure/README.md) list every release with both force components.

## How the search works

The [solver](../src/barrier/simulate.py) couples MoorDyn-C to the screen, independently moving buoys, each with one fitting below its floats, and [paired tension-only branches](../src/barrier/bridle.py) from the post top and foot to that fitting. Each test starts with 80 s of settling, including a 20 s ramp. The recording lasts at least 10 s and at least two complete periods, rounded up to a whole second. Loads are captured at 240 Hz with 0.26 ms maximum internal line step. Surge and immersion diagnostics use 12 Hz.

The [search](../src/barrier/limits.py) follows the signed order in [limits.json](../data/limits.json). On each combined path a scale factor multiplies height, current and wind. Its square root multiplies period. All forcing is normal to the barrier. The program counts changes of side and flags falls above 1% on the grid, then bisects the first crossing interval three times. The endpoints are adjacent tested values. A narrow excursion between sampled points could go undetected. Each of the seven crossing paths changes side once. The path with current opposing the waves first drops from about 0.18 kN at zero current to 0.11 kN at −0.25 m/s.

[The 107 evaluations](../data/derived/limits/evaluations.csv) cover 79 distinct weather settings plus 28 numerical checks. [The brackets](../data/derived/limits/brackets.csv) include both components of the coincident anchor force. [The seven least severe combinations](../data/derived/limits/minimal.csv) have no tested crossing with the same current sign, no higher height, period, absolute current, wind and blockage, and at least one lower input. This ranking treats longer periods as more severe for comparison only. The seven combinations include the flagged 5 s extrapolation. They give no unique minimum over arbitrary directions and combinations of weather.

[The numerical checks](../data/derived/limits/numerics.csv) repeat both ends of all seven anchor crossings. Halving both time steps changes the anchor peaks by at most 41 N, with the largest change beyond the breaking estimate. Increasing settling to 120 s changes them by at most 18 N. All 14 endpoints stay on their original side of the reference. The closest endpoint, the upper end of the 8 s wave-height path, is 200 N above the reference. This is far smaller than the uncertainty in the reference and inputs. No buoy–post contact occurs at either 5 s endpoint.

## Where the assumptions become important

- At depth d = 7.1 m the viewer flags height H at or above the smaller of 0.142 L tanh(kd) and 0.78 d. L = 2π/k uses the linear dispersion relation. These [two approximate breaking criteria](https://ic-coast.com/tools/shoaling/) do not account for the site slope or wave–current interaction. Exceedances remain visible for audit and are excluded from the headline count.
- The [Ursell parameter](https://upload.wikimedia.org/wikipedia/commons/1/1c/Shore_protection_manual_-_USACE-p16021coll11-1939.pdf#page=81) is H L²/d³. A value above 25 triggers an additional caution here. It is a screening choice. Smaller values do not establish linear accuracy. Regular wave heights describe individual waves. [Directional sea states](../data/derived/longrun/README.md) use a separate spectral calculation.
- The screen follows the surface, even when a mooring buoy goes under. The [freeboard study](freeboard.md) instead lets posts move vertically. Blockage increases drag through a linear mixture. Current is applied to the screen and buoys. Line-node hydrodynamics, breaking-wave impact, second-order drift, reflection, neighbouring reaches and end restraints remain uncertain or absent.

Run `just limits 3` followed by `just crossings 3` from the checkout. `just failure 3` then rebuilds the release replays from the saved crossings and half-hour records. The search reuses evaluations when the solver, layout, bathymetry, input settings and numerical parameters still match. Use the website to compare loads without rewriting the archive. For a fresh refinement change the appropriate `level_N` in the configuration and rerun both commands. The paired replays verify the simulated peak and the side of the reference at both endpoints.
