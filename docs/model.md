# How the barrier model works

This is a test of the modelling workflow and of sensitivity to assumptions. The current calculation has six idealized mooring legs and a flexible 100 m screen. There is no line-by-line model of the entire installation. The results cannot support anchor sizing, working loads, removal criteria, navigation or failure forecasts.

## Evidence and geometry

The [source catalogue](../data/README.md) identifies the data, extraction windows and time references. The [reported configuration](../data/barrier-inputs.json) keeps the owner's inputs, details inferred in an earlier discussion and the supplier dimensions separate. The [numerical inputs](../data/illustrative-reach.json) include assumed geometry, material properties and cases.

The 68 April map positions are surface fixes. The 58 candidate labels, eight station labels and two unclassified entries are interpretations. The 2022 proposal and July 2023 installation are separate records. Neither identifies today's connections. We use the nearest point on the relevant drawn route for a distance check. A horizontal distance over 35 m is incompatible with a straight, unstretched 35 m leg to that route, even at zero depth. A shorter distance alone proves no connection. The [verification register](../data/templates/README.md) can record field matches.

The survey uses WGS 84 / UTM zone 16N, EPSG:32616. Blender's metric scene subtracts 468200 m east and 2256100 m north for precision. Z is positive up. GPS markers lie at the nominal water surface. The native 4 m satellite pixels supply seabed elevations where present. The raster's vertical reference is unspecified. The overview exaggerates vertical relief eight times. Of 233 echo soundings, 177 overlap this grid and their mean absolute elevation difference is 1.166 m. Shared validation data, vertical references and survey dates limit the interpretation of this statistic. The model preserves gaps in coverage.

The pilot starts at chainage 285.830 m, centred on the mapped main route. Its local X runs along the 100 m chord toward grid bearing 37.45534°, Y is positive toward shore and Z is up. Depths at the five stations are 6.9, 7.0, 7.1, 7.2 and 7.2 m. MoorDyn uses the median, a **flat 7.1 m bottom**. The survey terrain underneath the animated overlay is context. Individual anchors do not follow the gridded relief.

| Assumed element | Representation |
| --- | --- |
| Offshore legs O1–O5 | X = 0, 25, 50, 75, 100 m. Bottom ends at Y = −20 m. |
| Inshore leg I1 | Opposes O3 at X = 50 m. Bottom end at Y = +20 m. |
| One mooring | 10 m of chain in five elements and 25 m of rope in ten, joined by a 2 kg free point. Fixed bed end, moving upper end. |
| Chain | 3 kg/m, equivalent diameter 22 mm, EA 20 MN. Hydraulic diameter and bar diameter are different quantities. |
| Rope | 0.42 kg/m, diameter 22 mm, EA 0.9 MN. No measured wet cyclic force–extension curve. |
| Screen | 1 m draft, 0.5 m freeboard, combined longitudinal EA 1.4 MN, axial damping 12 kN·s, effective inertia 65 kg/m. |
| Ends | Free in Y except for their moorings. Half a station's local loading width at each end. No adjoining spans or shore fixity. |

At rest the distance between endpoints is only √(20² + 7.1²) = 21.22 m. A straight 35 m leg at that depth would span 34.27 m horizontally. This allows roughly 14.27 m of offshore-leg travel under shoreward forcing before the straight span reaches 35 m. Sag, seabed contact and stretch change the response. This choice explains much of the large movement even in light weather. Offsets are measured from the original straight line, including the mean shift. They are not oscillation amplitudes.

## From waves to drag

[Regular cases](../src/barrier/simulate.py) interpret the entered pair as a **single 2 m crest-to-trough wave with period 5 s directly at the reach**. This is a repeatable comparison. Significant height Hs and peak period Tp describe a spectrum, so this convention cannot represent all waves in that sea state. [SWAN cases](../data/derived/transect/README.md) instead prescribe local boundary spectra 356 m seaward. The [irregular-wave archive](../data/derived/irregular/README.md) describes the transfer to individual waves. The nearest regional wave grid is about 11 km away. A gap in depth coverage separates it from this transect. No June 2024 event or offshore record was used as a boundary condition.

In water depth d, solve ω² = g k tanh(kd). For a single normally incident wave with amplitude a = H/2,

```text
η(y,t) = a cos(k y − ω t)
u(y,t) = a ω cosh(k(d − draft/2)) / sinh(kd) × cos(k y − ω t)
```

For irregular seas sum the individual components with their own phases and wavenumber vectors, projecting velocity onto the shoreward normal. The horizontal speed is taken at half the draft below still water. For each 1 m node spacing use the signed velocity relative to the screen. Forces per metre are

```text
Uwater = current + u − screen velocity
Uair   = wind − screen velocity
Cwet   = (1 − b) × 0.25 + b × 1.10
Fwater = ½ × 1025 × draft     × Cwet × Uwater × |Uwater|
Fair   = ½ × 1.225 × freeboard × 0.25 × Uair   × |Uair|
```

The blockage fraction b is loaded depth divided by draft, 0.20 in the baseline. This linear mixture uses gross panel area. It has no measured site calibration. The assumed wind is 15 m/s and the current is 1.5 m/s, both toward shore. No separate force is added for the reported wave power. As a check, a regular 2 m wave at 5 s in still water of depth 7.1 m gives wavelength 33.82 m, group velocity 4.66 m/s and energy flux ρgH²Cg/8 ≈ **23.45 kW/m**. This calculation and the reported 5 kW/m have different or unknown definitions. Resolving the difference requires the source spectrum and measurement location. See the [flux calculation](../data/derived/validation/wave-power.json), [USACE Coastal Engineering Manual](https://usace.contentdm.oclc.org/digital/api/collection/p266001coll1/id/2320/download#page=162) and [linear wave theory](https://www.govinfo.gov/content/pkg/GOVPUB-TD2-PURL-gpo161099/pdf/GOVPUB-TD2-PURL-gpo161099.pdf#page=126).

## Coupling and checks

The [screen](../src/barrier/simulate.py) has 101 nodes with fixed X. Their Z follows the local wave surface. Each neighbouring pair of current length L, reference length Δx and length rate L′ carries max(0, [EA(L − Δx) + damping × L′] / Δx). The Y components act equally and oppositely on adjacent nodes. At each update, add external drag and the last mooring reactions, update Y velocity then position, evaluate the new elevation and advance [MoorDyn-C](../src/barrier/mooring.py) along the prescribed upper-end trajectories. See the [MoorDyn line and input conventions](https://moordyn.readthedocs.io/en/latest/inputs.html).

The standard coupling interval is 1/240 s. The integrator passes a maximum MoorDyn time step of 1/4080 s. A half-cosine ramp over 20 s is included in the 80 s discarded warm-up. Slack legs can produce a catenary initialization warning. The convergence comparison includes a 120 s warm-up to check for residual start-up effects. Motion and line-end tensions in the replays are sampled at 24 Hz.

| Regular case | Peak top tension | Peak net axial tension | Largest offset |
| --- | ---: | ---: | ---: |
| Light weather, 0.5 m wave, 0.2 m/s current, 5 m/s wind | 0.63 kN | 4.34 kN | 14.87 m |
| Clean mesh, b = 0 | 20.02 kN | 42.45 kN | 17.02 m |
| Case 1, b = 0.20 | 29.49 kN | 56.57 kN | 17.65 m |
| Heavy blockage, b = 0.60 | 45.25 kN | 77.94 kN | 18.58 m |
| Shorter mooring, 24 m rope | 29.70 kN | 56.64 kN | 16.61 m |

The [table](../data/derived/sim/summary.csv) contains separate maxima over ten simulated seconds. They need not occur at the same instant. Top tension is the magnitude at the rope's upper end. Anchor tension is the magnitude at the fixed end of the chain. Its horizontal component is a magnitude and vertical is signed positive up. The net row is the largest combined longitudinal force in any model segment. This calculation gives no load split between individual tension ropes. The [supplier sheet](https://www.hmbsargassumproject.com/_files/ugd/fd8bb9_9fdc9390262d4241ad8267faa61b8c91.pdf) lists 16 Tn combined for both longitudinal ropes. It gives no installed anchor capacity. Do not divide that figure by the plotted loads to compute a safety factor.

[Checks and perturbations](../data/derived/validation/sweep.csv) separate numerical errors from input uncertainty.

- With current only, the calculated mean screen drag is 48.431 kN, matching ½ × 1025 × 100 × 0.42 × 1.5² N. Still water leaves 3.2 N of peak top tension in this slack geometry.
- Case 1 mean drag is 61.783 kN. The mean signed sum of drag and mooring reactions is 0.018 N over two periods. This is a time-averaged balance. Instantaneous acceleration is nonzero.
- Halving the coupling interval changes the peak from 29.490 to 29.494 kN. Using 0.5 m screen spacing with smaller time steps gives 29.484 kN. Net peak axial tension moves from 56.57 to 57.24 kN. A coarse 5 m screen gives only 50.40 kN.
- Changing the rope EA from half to twice the illustrative value moves peak top tension from 25.62 to 32.31 kN. This sensitivity is substantially larger than the time-step effect.

## What remains unresolved

The screen solves transverse motion only. Instantaneous surface-following motion assumes sufficient buoyancy at every station, including at short wavelengths. There is no heave response curve, float submergence, net lift, entrained biomass transport, wave inertia force on the screen, second-order drift or transmitted/reflected wave solution. MoorDyn calculates line dynamics and contact with a flat bed. Ambient current and waves act on the screen and reach the lines through their moving upper ends. They are not separately applied to submerged line nodes. SWAN omits current and uses a one-dimensional bed. The imposed current therefore has no effect on dispersion or refraction. Linear kinematics are particularly questionable for the larger, longer waves in shallow water. View these runs as sensitivity experiments.

The [saved scenes](../models/) use the same solver samples as the [3D replay](../reports/replay.html). Video frame 1 corresponds to sample 0. The final inclusive solver sample is available in Blender and omitted from the MP4. Sargassum fragments, material texture, reflections and short ripples are visual detail. The water mesh check measures numerical reproduction of the specified surface. It cannot establish field accuracy.

A useful calibration dataset would pair verified bottom and surface connections with installed lengths, preloads, chain touchdown, wet rope force–extension data, float displacement, submerged panel area and fouling photographs. Time-align tension on several neighbouring legs with local directional waves, water level and current at the screen. Keep separate time intervals for tuning and checking the response. Installation limits require qualified engineering review of components and direction-dependent anchor resistance.
