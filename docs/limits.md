# Load comparisons along ten weather paths

[Explore all cases](../reports/limits.html) · [See the rigging](../reports/cutaway.png) · [Compare freeboard](freeboard.md)

Seven paths reach the assumed anchor load below the estimated wave-breaking height. An eighth crosses only beyond that estimate. No path reaches the combined catalogue strength of the longitudinal ropes. **The search locates simulated load crossings. It cannot establish the weather that will damage the installed barrier.** All results depend on the [illustrative 100 m reach](model.md). The search keeps the anchors fixed. [A separate what-if](#if-an-anchor-lets-go) releases each anchor at the comparison load. Nothing else can break.

## What the reference loads mean

| Component | Comparison load | Evidence and interpretation |
| --- | ---: | --- |
| Any one anchor | 6 metric tons-force = 58.8399 kN | An earlier unverified spreadsheet summary mentions “estimated 6 tons” for a 10 in × ¾ in stainless wedge anchor in limestone. The owner has since specified the 2022 filing's 20 × 200 mm anchor, which has no pull test here either. The [input record](../data/barrier-inputs.json) contains no test, loading direction, definition of working or ultimate load, or unit convention. This is a hypothetical value applied to the magnitude of simultaneous horizontal and vertical anchor forces. |
| Both longitudinal ropes together | 16 metric tons-force = 156.9064 kN | The [Okeanis SP_01.1 sheet](https://www.hmbsargassumproject.com/_files/ugd/fd8bb9_9fdc9390262d4241ad8267faa61b8c91.pdf) lists 16 Tn total breaking strength, 8 Tn per longitudinal rope. The model uses one combined axial member. The division between the actual ropes is unknown. An unequal split can place one rope under greater load. |

The conversion assumes 9.80665 kN per metric ton-force. Neither value rates a bridle, mooring rope, buoy, connector or chain. The viewer leaves those comparisons blank until the reader supplies a value.

## Anchor resultant against 58.84 kN

Case 1 has a regular 2 m wave with a 5 s period, shoreward 1.5 m/s current and 15 m/s wind, and 20% blockage. It gives 30.09 kN at O3. Except where indicated, other conditions remain at Case 1. In the last column H and V are the two components at the upper endpoint. Negative current runs seaward.

| Test | Last below → first at or above | Resultant, kN | Leg | H / V, kN | Interpretation |
| --- | --- | ---: | --- | --- | --- |
| [Shoreward current](../reports/crossings/anchor-current.html) | 2.5 → 2.5625 m/s | 58.21 → 60.27 | O3 | 59.13 / 11.63 | Peak screen offset 21.0 m |
| [Seaward current alone](../reports/crossings/anchor-reverse_current.html) | −1.625 → −1.6875 m/s | 58.06 → 62.61 | I1 | 61.59 / 11.27 | No wind or waves. Offset 31.3 m exceeds the 20 m offshore anchor alignment. |
| [Seaward current with waves and wind](../reports/crossings/anchor-opposing_current.html) | −1.375 → −1.4375 m/s | 57.83 → 62.19 | I1 | 61.41 / 9.80 | Offset 29.3 m. The load initially falls as the flow reverses. |
| [Wave height at 8 s](../reports/crossings/anchor-height_T8.html) | 3.75 → 3.8125 m | 58.15 → 59.11 | O3 | 57.68 / 12.91 | Below the 5.42 m breaking estimate. An Ursell number of 40.7 indicates large nonlinear effects are possible. |
| [Wave height at 5 s](../reports/crossings/anchor-height_T5.html) | 4.25 → 4.3125 m | 58.61 → 59.54 | O3 | 58.18 / 12.66 | **Both points exceed the 4.16 m breaking estimate.** At 4 m, the largest tested height below it, the peak was 54.94 kN. |
| [Combined, 20% blocked](../reports/crossings/anchor-combined.html) | ×1.39375 → ×1.4125 | 58.77 → 60.36 | O3 | 59.10 / 12.28 | 2.83 m wave at 5.94 s, 2.12 m/s current, 21.2 m/s wind |
| [Combined, 60% blocked](../reports/crossings/anchor-combined_blocked.html) | ×1.125 → ×1.15 | 58.64 → 61.28 | O3 | 60.11 / 11.90 | 2.3 m wave at 5.36 s, 1.725 m/s current, 17.25 m/s wind |
| Period from 3.5 to 12 s, height 2 m | Below throughout | max 36.22 | O3 | — | Largest at 12 s. Longer periods at this depth deserve a nonlinear wave treatment. |
| Wind from 15 to 40 m/s | Below throughout | max 33.27 | O3 | — | Wind acts on the exposed 0.5 m of screen independently of wave growth. |
| [Blockage](../reports/crossings/anchor-blockage.html) | 95 → 97.5% | 58.82 → 59.68 | O3 | 58.59 / 11.37 | Only an almost fully clogged net crosses. The lower point is 16 N below the comparison. |

Only one inshore leg resists seaward motion in this reach. The two seaward thresholds are especially sensitive to the assumed geometry. The anchor feels upward pull at each upper endpoint. Local rock resistance under the combined load, chain touchdown and actual load sharing need field verification.

## Combined longitudinal force

The largest combined force was 132.91 kN, about 85% of the 156.91 kN comparison, at scale 1.8 on the 20% blocked path. That point has a 3.6 m wave every 6.71 s, current of 2.7 m/s and wind of 27 m/s. The highest seaward-current case with waves gives 129.75 kN. Case 1 gives 56.97 kN.

[The other comparison loads](../reports/limits.html#scan) use the same points. In particular, 78.4532 kN represents one rope's catalogue strength under an extreme assumption that it takes the entire combined force. That comparison is first crossed between 2 and 2.25 m/s of shoreward current, 40% and 60% blockage, or 3 and 3.5 m of regular wave height at either test period. All 100 results are available in [levels.csv](../data/derived/limits/levels.csv).

## If an anchor lets go

[Watch the shoreward-current sequence](../reports/three.html?case=release-current) · [Compare all twelve](../reports/limits.html#release)

`just failure` repeats the eight regular-wave crossings and the four half-hour seas that reached 58.84 kN, with one added rule. When the resultant at a bed fitting reaches that load, MoorDyn detaches the chain and the calculation continues with the loose end. **The release load is the same unverified estimate. These runs show how the modelled reach sheds load after a release. They cannot say when or whether an installed anchor lets go.**

| Replay | Releases, seconds into the clip | Outcome in the clip | Peak net tension, kN |
| --- | --- | --- | ---: |
| [Shoreward current, 2.5625 m/s](../reports/three.html?case=release-current) | O3 3.19 · O2, O4 3.45 · O1, O5 11.87 · I1 27.94 | All six | 136.51 |
| [8 s waves, 3.8125 m](../reports/three.html?case=release-height_T8) | O3 3.08 · O2, O4 10.65 | 3 of six released in 56 s | 138.97 |
| [5 s waves, 4.3125 m](../reports/three.html?case=release-height_T5) | O3 3.26 · O2, O4 8.05 · O1, O5 22.82 · I1 43.34 | All six. **Beyond the breaking estimate.** | 142.45 |
| [Combined, 20% blocked, ×1.4125](../reports/three.html?case=release-combined) | O3 3.02 · O2, O4 3.15 · O1, O5 14.39 · I1 31.68 | All six | 135.77 |
| [Combined, 60% blocked, ×1.15](../reports/three.html?case=release-combined_blocked) | O3 3.11 · O2, O4 3.18 · O1, O5 13.42 · I1 34.93 | All six | 136.32 |
| [Clogged net, 97.5% blocked](../reports/three.html?case=release-blockage) | O3 3.35 · O2, O4 7.97 · O1, O5 17.83 · I1 43.13 | All six | 136.61 |
| [Seaward current alone, −1.6875 m/s](../reports/three.html?case=release-reverse_current) | I1 2.00 | The five offshore legs catch the reach, about 57 m from its line at the end | 89.20 |
| [Seaward current with waves and wind, −1.4375 m/s](../reports/three.html?case=release-opposing_current) | I1 4.95 | The five offshore legs catch the reach, about 57 m from its line at the end | 88.57 |
| [Sea B, seed 43](../reports/three.html?case=release-b-43), from 649 s | O3 4.13 | 1 of six released in 50 s | 105.93 |
| [Sea C, seed 17](../reports/three.html?case=release-c-17), from 8 s | O3 4.94 · O2 5.12 · O4 5.59 · O1 15.85 · O5 35.01 · I1 59.10 | All six | 139.76 |
| [Sea C, seed 29](../reports/three.html?case=release-c-29), from 48 s | O2 4.81 · O3 52.30 | 2 of six released in 60 s | 118.68 |
| [Sea C, seed 43](../reports/three.html?case=release-c-43), from 197 s | O3 4.40 · O4 13.09 · O2 45.51 | 3 of six released in 60 s | 110.87 |

In all six shoreward regular cases the first release starts a sequence. The centre leg goes first, then its two neighbours. In five of them the end legs and the single inshore leg also release, and the screen ends 73 to 78 m from its line. With 8 s waves the end legs hold for the rest of the clip. During these sequences the net tension reaches 136 to 142 kN, 87 to 91% of the 156.91 kN comparison for both longitudinal ropes. The largest value with fixed anchors was 132.91 kN. With a seaward current only the inshore anchor releases, and the reach swings about 57 m before the five offshore legs take the load. The irregular seas range from one release to all six. A clip follows at most 60 s, so later releases in a half-hour record are not counted.

- The rule is checked at 240 Hz. It is armed 2 s into a regular-wave recording and from the start of a half-hour record. The steady seaward current already holds 62.61 kN when the rule is armed, so I1 releases at once. Every other release is within 0.17% of the load.
- All six anchors use the same value, and a release is instant and complete. Identical legs under symmetric forcing therefore release in pairs. Real fittings differ, can drag and can weaken under repeated loading.
- The two ends of the 100 m reach are free. Neighbouring sections neither restrain a drifting reach nor inherit its load. The bottom is flat at 7.1 m with no reef, shoal or shore to ground on.
- A loose chain slides without seabed friction. Its submerged weight is about 0.3 kN, small beside the loads here.
- Ropes, bridles, the net, buoys and connectors cannot break. [Colour by load](interactive.md#colour-by-load) shows how close each one comes to a load the reader enters. The [files](../data/derived/failure/README.md) list every release with both force components.

## How the search works

The [solver](../src/barrier/simulate.py) couples MoorDyn-C to the screen, independently moving buoys, each with one fitting below its floats, and [paired tension-only branches](../src/barrier/bridle.py) from the post top and foot to that fitting. Each test starts with 80 s of settling, including a 20 s ramp. The recording lasts at least 10 s and at least two complete periods, rounded up to a whole second. Loads are captured at 240 Hz with 0.26 ms maximum internal line step. Surge and immersion diagnostics use 12 Hz.

The [search](../src/barrier/limits.py) follows the signed order in [limits.json](../data/limits.json). On each combined path a scale factor multiplies height, current and wind. Its square root multiplies period. All forcing is normal to the barrier. The program counts changes of side and flags falls above 1% on the grid, then bisects the first crossing interval three times. The endpoints are adjacent tested values. A narrow excursion between sampled points could go undetected. Each of the eight crossing paths changes side once. The path with current opposing the waves first drops from about 0.29 kN at zero current to 0.20 kN at −0.25 m/s.

[The 114 evaluations](../data/derived/limits/evaluations.csv) cover 82 distinct weather settings plus 32 numerical checks. [The brackets](../data/derived/limits/brackets.csv) include both components of the coincident anchor force. [The eight least severe combinations](../data/derived/limits/minimal.csv) have no tested crossing with the same current sign, no higher height, period, absolute current, wind and blockage, and at least one lower input. This ranking treats longer periods as more severe for comparison only. The eight combinations include the flagged 5 s extrapolation. They give no unique minimum over arbitrary directions and combinations of weather.

[The numerical checks](../data/derived/limits/numerics.csv) repeat both ends of all eight anchor crossings. Halving both time steps changes the anchor peaks by at most 20 N. Increasing settling to 120 s changes them by at most 25 N. All 16 endpoints stay on their original side of the reference. The closest endpoint, the lower end of the blockage path, stays 12 N below the reference with halved steps. This is far smaller than the uncertainty in the reference and inputs. No buoy–post contact occurs at either 5 s endpoint.

## Where the assumptions become important

- At depth d = 7.1 m the viewer flags height H at or above the smaller of 0.142 L tanh(kd) and 0.78 d. L = 2π/k uses the linear dispersion relation. These [two approximate breaking criteria](https://ic-coast.com/tools/shoaling/) do not account for the site slope or wave–current interaction. Exceedances remain visible for audit and are excluded from the headline count.
- The [Ursell parameter](https://upload.wikimedia.org/wikipedia/commons/1/1c/Shore_protection_manual_-_USACE-p16021coll11-1939.pdf#page=81) is H L²/d³. A value above 25 triggers an additional caution here. It is a screening choice. Smaller values do not establish linear accuracy. Regular wave heights describe individual waves. [Directional sea states](../data/derived/longrun/README.md) use a separate spectral calculation.
- The screen follows the surface, even when a mooring buoy goes under. The [freeboard study](freeboard.md) instead lets posts move vertically. Blockage increases drag through a linear mixture. Current is applied to the screen and buoys. Line-node hydrodynamics, breaking-wave impact, second-order drift, reflection, neighbouring reaches and end restraints remain uncertain or absent.

Run `just limits 3` followed by `just crossings 3` from the checkout. `just failure 3` then rebuilds the release replays from the saved crossings and half-hour records. The search reuses evaluations when the solver, layout, bathymetry, input settings and numerical parameters still match. Use the website to compare loads without rewriting the archive. For a fresh refinement change the appropriate `level_N` in the configuration and rerun both commands. The paired replays verify the simulated peak and the side of the reference at both endpoints.
