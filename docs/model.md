# How the barrier model works

This is a test of the modelling workflow and of sensitivity to assumptions. The current calculation has six idealized mooring legs and a flexible 100 m screen. A second calculation repeats that leg pattern along [the whole mapped route](#the-whole-mapped-route) at assumed positions. There is no line-by-line model of the installation as built. The results cannot support anchor sizing, working loads, removal criteria, navigation or failure forecasts.

## Evidence and geometry

The [source catalogue](../data/README.md) identifies the data, extraction windows and time references. The [reported configuration](../data/barrier-inputs.json) keeps the owner's inputs, details inferred in an earlier discussion and the supplier dimensions separate. The [numerical inputs](../data/illustrative-reach.json) include assumed geometry, material properties and cases.

The 68 April map positions are surface fixes. The 58 candidate labels, eight station labels and two unclassified entries are interpretations. The 2022 proposal and July 2023 installation are separate records. Neither identifies today's connections. We use the nearest point on the relevant drawn route for a distance check. Under the restrictive assumption that a surface mark is vertically above an anchor, 31 candidates exceed a 35 m straight horizontal span to the route. With 1.85 m of horizontal bridle reach, 25 exceed 36.85 m. With the sketch’s longer rope, 14 exceed 41.85 m. The [map](../reports/site.html) and [offset table](../data/derived/offset-check.csv) let you audit these comparisons. They ignore vertical separation, stretch, sag and drift of the barrier. No offset confirms a connection. The [verification register](../data/templates/README.md) can record field matches.

The survey uses WGS 84 / UTM zone 16N, EPSG:32616. Blender's metric scene subtracts 468200 m east and 2256100 m north for precision. Z is positive up. GPS markers lie at the nominal water surface. The native 4 m satellite pixels supply seabed elevations where present. The raster's vertical reference is unspecified. The overview exaggerates vertical relief eight times. Of 233 echo soundings, 177 overlap this grid and their mean absolute elevation difference is 1.166 m. Shared validation data, vertical references and survey dates limit the interpretation of this statistic. The model preserves gaps in coverage.

The pilot starts at chainage 285.830 m, centred on the mapped main route. Its local X runs along the 100 m chord toward grid bearing 37.45534°, Y is positive toward shore and Z is up. Depths at the five stations are 6.9, 7.0, 7.1, 7.2 and 7.2 m. MoorDyn uses the median, a **flat 7.1 m bottom**. The survey terrain underneath the animated overlay is context. Individual anchors do not follow the gridded relief.

| Assumed element | Representation |
| --- | --- |
| Offshore legs O1–O5 | X = 0, 25, 50, 75, 100 m. Bottom ends at Y = −20 m. |
| Inshore leg I1 | Opposes O3 at X = 50 m. Bottom end at Y = +20 m. |
| One mooring | Fixed bed anchor → 10 m of chain in five elements → free 2 kg junction → 25 m of rope in ten elements → moving eye under a dedicated buoy. |
| Chain | 12 mm hot dip galvanized, from the 2022 filing. 3 kg/m, equivalent diameter 22 mm, EA 20 MN. Hydraulic diameter and bar diameter are different quantities. |
| Rope | 1 inch high tenacity polyester, from the 2022 filing. Assumed 0.49 kg/m and EA 1.2 MN. The solver uses a 21.3 mm volume-equivalent diameter, so the rope sinks as polyester does, with its drag coefficient raised to 1.43 to keep the drag of the full 25.4 mm. No measured wet cyclic force–extension curve. |
| Bridle | Two 2 m ties per buoy, from the post top and the post foot to one shared eye below the floats, where the mooring rope also attaches. Axial rigidity EA 300 kN and axial damping 700 N·s/m per tie. |
| Separate mooring buoy | Twin 0.54 m diameter × 0.16 m tall oblate floats with 50 L combined displacement. One eye 0.40 m below the stack centre and no upper eye, 9 kg dry mass, 26 kg added inertia, drag coefficient 0.9. |
| Screen | 1 m draft, 0.5 m freeboard, combined longitudinal EA 1.4 MN, axial damping 12 kN·s, effective inertia 65 kg/m. |
| Bed anchors | Fixed. Only the [release what-if](limits.md#if-an-anchor-lets-go) lets a chain detach, at the hypothetical 58.84 kN comparison. |
| Ends | Free in Y except for their moorings. Half a station's local loading width at each end. No adjoining spans or shore fixity. |

### Owner specifications, 21 December 2026

The owner supplied the post float volumes, 15 L for the lower float and 7 L for the smaller one above it. With a post every metre this gives 22 L/m in place of the estimated 22.5 L/m. It enters only the [vertical-motion study](freeboard.md). The owner also chose the [2022 filing](../references/README.md) for the rope, chain and anchor, with rope length as needed. The whole-route model fits each rope to its own mapped anchor. The 100 m pilot has no surveyed anchors and keeps its 25 m rope as a test length.

The filing names the rope but gives no mass or stretch. The mass is typical of three-strand polyester at that size, and the earlier assumed EA is scaled by rope area. The chain was already modelled at this size. The filed anchor is a 20 × 200 mm 316 stainless wedge anchor bonded with Hilti HIT-RE 500 V3. The model still holds anchors fixed, and the 58.84 kN comparison is unchanged because no pull test in this rock is available. These changes apply to every run. Units and boundary conditions are unchanged.

### Reading the sketch

The [assembly](../reports/rigging.html) follows the owner's clarification. The net is attached continuously to the full height of every post. Both branches end at the single fitting below the floats of a dedicated buoy: the upper branch from the top of the post and the lower branch from its bottom. The outgoing mooring rope attaches to the same fitting, as shown in the [cross-section](../reports/cutaway.png). An earlier version of the model ran the upper branch to a second eye 0.62 m higher on the buoy stem. The owner has since specified the shared lower eye and 2 m branches. That change applies to every run: the pilot, the irregular and long records, the sensitivity, crossing and release studies, and the whole route. The buoy keeps its 50 L floats, its 0.40 m eye-to-centre distance and the same branch stiffness and damping. Units and boundary conditions are unchanged. The longer branches move the neutral eye 0.68 m farther from the post and 0.31 m higher, so the whole-route rope lengths, re-fitted to the same anchor centerline, come out about 0.6 m shorter. The centre post has two such systems, with separate buoys on opposite sides. The screen's own floats sit on its posts. The sketch gives 0.50 m freeboard, 1.00 m draft, 30 m of outgoing rope, 10 m of chain and nominal 25 m outer and 100 m inner spacing. The written account gives approximately 25 m of rope and 75 m inner spacing. The baseline uses 25 m rope and the [sensitivity study](freeboard.md) also tests 30 m. One interior opposing leg in a short reach cannot reproduce the load sharing of either inshore spacing along the installation.

The sketch does not dimension the short branches. The owner gives 2 m for both. Equal lengths are therefore specified, not measured. The 50 L buoy estimate comes from an earlier summary of an unavailable spreadsheet. The stem length, float shape, branch properties and contact response need measurement. The [field register](../data/templates/README.md) records them separately.

At initialization, each branch spans 1.50/2 = 0.75 m vertically and √(2² − 0.75²) = 1.85 m horizontally, so the shared eye starts level with mid-post, 0.25 m below still water. The straight anchor-to-eye distance is √(18.15² + 6.85²) = 19.40 m. A 35 m leg at that elevation spans at most 34.32 m horizontally. The offshore buoy can travel about 16.18 m toward shore before this simple straight-span estimate is reached. Sag, seabed contact and stretch change the response. This choice explains much of the large movement even in light weather. Offsets are measured from the original straight line, including the mean shift. They are not oscillation amplitudes.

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

The [screen](../src/barrier/simulate.py) has 101 nodes with fixed X. Their Z follows the local wave surface in the regular and directional baseline runs. The [freeboard experiment](freeboard.md) solves vertical motion separately. Each neighbouring pair of current length L, reference length Δx and length rate L′ carries max(0, [EA(L − Δx) + damping × L′] / Δx). The Y components act equally and oppositely on adjacent nodes.

For each [bridle](../src/barrier/bridle.py), let l be the current branch length and l₀ the unloaded length. The tension vanishes for l ≤ l₀. Otherwise it is max(0, EA(l − l₀)/l₀ + c dl/dt). Upper and lower forces act along their own chords from the post top and post foot to the shared eye. Each branch pulls equally and oppositely at its two ends. The solver sums the forces on each post and each buoy. The eye, both branch ends and the rope end move together with the upright buoy. The constraint prevents pitch, so the calculation cannot resolve rotation or bending loads on the fittings. The buoy and post can press together on the slack side. A unilateral spring and damper (65 kN/m, 1.4 kN·s/m) start at a horizontal separation of 0.44 m. This is a numerical approximation to contact.

At each update the screen moves under drag, chord forces and bridle and contact reactions. The six mooring buoys independently move across the reach in Y and vertically in Z. Each buoy remains upright and its X stays at its post station. The forces include both branch reactions, contact, the previous rope reaction, weight, hydrostatic lift from the immersed portions of the two assumed ellipsoids, and quadratic drag. The vertical water-speed estimate follows the surface encountered by the moving eye. The integrator updates velocities before positions. [MoorDyn-C](../src/barrier/mooring.py) advances along each eye trajectory and returns rope forces for the next update. See the [MoorDyn input conventions](https://moordyn.readthedocs.io/en/latest/inputs.html).

The standard coupling interval is 1/240 s. The integrator passes a maximum MoorDyn time step of 1/4080 s. A half-cosine ramp over 20 s is included in the 80 s discarded warm-up. Slack legs can produce a catenary initialization warning. The convergence comparison includes a 120 s warm-up to check for residual start-up effects. Motion and line-end tensions in the replays are sampled at 24 Hz.

| Regular case | Rope at buoy eye | Anchor | Upper bridle | Lower bridle | Net axial | Largest offset |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Light weather, 0.5 m wave, 0.2 m/s current, 5 m/s wind | 0.37 kN | 0.36 kN | 0.39 kN | 0.07 kN | 2.83 kN | 16.59 m |
| Clean mesh, b = 0 | 20.41 kN | 20.36 kN | 15.66 kN | 5.98 kN | 42.69 kN | 18.90 m |
| Case 1, b = 0.20 | 30.14 kN | 30.09 kN | 22.43 kN | 9.54 kN | 56.97 kN | 19.51 m |
| Heavy blockage, b = 0.60 | 46.35 kN | 46.30 kN | 33.06 kN | 16.07 kN | 78.66 kN | 20.41 m |
| Shorter mooring, 24 m rope | 30.31 kN | 30.25 kN | 22.73 kN | 9.39 kN | 57.01 kN | 18.47 m |

The [table](../data/derived/sim/summary.csv) contains separate maxima over ten simulated seconds. They need not occur at the same instant. Top tension is the magnitude at the rope's upper end. Anchor tension is the magnitude at the fixed end of the chain. Its horizontal component is a magnitude and vertical is signed positive up. The net row is the largest combined longitudinal force in any model segment. This calculation gives no load split between individual tension ropes. The [supplier sheet](https://www.hmbsargassumproject.com/_files/ugd/fd8bb9_9fdc9390262d4241ad8267faa61b8c91.pdf) lists 16 Tn combined for both longitudinal ropes. It gives no installed anchor capacity. Do not divide that figure by the plotted loads to compute a safety factor.

[Checks and perturbations](../data/derived/validation/sweep.csv) separate numerical errors from input uncertainty.

- With current only, the calculated mean screen drag is 48.431 kN, matching ½ × 1025 × 100 × 0.42 × 1.5² N. Still water leaves 9.2 N of peak top tension in this slack geometry.
- Case 1 mean screen drag is 62.032 kN. The mean signed sum of drag and post reactions is 2.87 N over two periods. This is a sampled time average. Instantaneous acceleration is nonzero. The largest downward load from a mooring assembly on a post is 6.23 kN.
- Halving both time steps changes the peak from 30.1448 to 30.1449 kN. Using 0.5 m screen spacing with a smaller coupling step gives 30.136 kN. The net peak axial tension moves from 56.97 to 57.64 kN. A coarse 5 m screen gives only 50.75 kN.
- Halving and doubling the assumed rope EA gives peaks of 26.91 and 32.26 kN. Using the sketch’s 30 m rope yields 29.38 kN and an offset of 24.70 m.
- Varying both bridle lengths from 1.75 to 2.25 m changes the lower-branch peak from 10.28 to 9.04 kN, even though the rope at the eye remains near 30 kN. A single rope reading can therefore conceal a material change in branch load.
- A 0.75 m/s reversed current alone puts the 12.38 kN peak at I1. In this short model one inshore leg can take most of the reverse load. This is particularly sensitive to the missing neighbouring spans.

The [long records](../data/derived/longrun/README.md) compare 24 Hz and 240 Hz peaks and different observation windows. The [conditional load search](limits.md) brackets reference crossings. The [freeboard study](freeboard.md) tests a change in function that can occur even without a material break.

## The whole mapped route

`just route` moves all 750 m of the mapped main barrier (30 sections of 25 m, combining the southern `Line 20` section with `Main Barrier`; the northern `Extension Anchors` layer is [solved separately](#the-extension)). Anchor coordinates come from the April 2026 `HMB Barrier Anchors` map layer, while attachment assignments, fixed 10 m chain lengths and adjusted rope lengths remain modelling assumptions until field-verified.

| Assumed element | Representation |
| --- | --- |
| Screen | 751 posts at 1 m on a smooth, slightly offshore-convex 750 m alignment fitted to the centerline between the offshore and inshore anchor coordinates (within ~1.5 m RMS across the full 750 m), with the pilot's stiffness, damping, inertia and drag plus `25 kN` longitudinal pretension in the default **Optimized** profile (or `100 kN` in the **High** tension profile). |
| Legs | All 45 distinct anchors from the `HMB Barrier Anchors` layer (excluding the `Anclajes Abril 2026` title pin and duplicate `86F`, 1.9 m from `86.0`): 31 offshore anchors (`79F`–`32`) and 14 inshore anchors (`77F`–`63`). The owner confirms that moorings attach only at the 25 m joints, where the posts are doubled. The 31 offshore anchors take the 31 joints in order and each inshore anchor takes the free joint nearest to it. Which anchor belongs to which joint is assumed. The outermost pair on each side holds the end posts. |
| Chain & rope | Chain length is fixed at 10 m on every leg. Each rope length is adjusted to its anchor's mapped coordinates, bed depth and nominal working elastic stretch so the working barrier sits along the anchor centerline, with 0.15 to 0.5 m of slack taken out of four inshore ropes (`80F`, `56`, `57`, `62`), with both end V-pairs (`79F`/`77F` at `0 m` and `32`/`63` at `750 m`) holding the longitudinal pretension. In both profiles all 45 ropes stay lifted clear of the bed (`>= 0.58 m` in still water, `>= 0.28 m` in waves). A **High** tension profile (`100 kN` / `5 kN`) is also provided for comparison. |
| Bed | Each anchor takes its depth between the August 2025 echo-sounded contours at its mapped position (42 of 45 anchors), with the satellite raster as the fallback for the three far-south anchors (`77F`, `79F`, `81F`) outside the 2025 contour footprint (`3.54` to `9.79 m` overall). Its chain lies on a flat bed at that depth. Depth along the screen is `5.32` to `8.76 m` (median `7.57 m`). |
| Motion | Every post surges shoreward, slides along the line and follows the passing surface. |
| Forcing | Current, wind and one regular wave travel along that same axis. Drag acts square to the net's present line and, with an assumed 0.10 m² of drag area per metre, along it. The wavenumber uses the median `7.57 m` depth. Amplitude is capped at `0.39` times the local depth, which Case 1 never reaches. |
| Ends | Terminated by the 3D-aligned south (`79F`/`77F`) and north (`32`/`63`) end V-anchor pairs at joints `0 m` and `750 m`, which physically carry both the longitudinal pretension of the 16-ton top and bottom lines and the lateral end balance. No shore connection. |

MoorDyn has a single flat bed, so each leg is lowered by the difference between that level and its own anchor depth, then raised again in the saved positions.

In still water the current's push on the net and the pull of the moorings balance to within 2%, along the line as well as across it, and no post slides more than 1.5 m from its starting place. Peak rope tensions in kN:

| Profile, waves | `32` | `63` | `79F` | `77F` | Largest interior leg | Top and bottom lines together |
| --- | --- | --- | --- | --- | --- | --- |
| Optimized, 2 m | 17.2 | 12.4 | 34.0 | 24.3 | 35.2 (`81F`) | 60.3 |
| Optimized, 5 m | 26.5 | 14.8 | 55.9 | 30.4 | 70.7 (`82F`) | 98.3 |
| High, 2 m | 52.7 | 65.6 | 80.0 | 93.4 | 41.7 (`82F`) | 125.1 |
| High, 5 m | 62.6 | 68.5 | 97.7 | 96.2 | 82.3 (`88F`) | 153.0 |

In the Optimized profile no anchor passes the unverified `58.84 kN` (6 Tn) comparison load up to 3 m waves. 4 pass it at 4 m and 22 at 5 m. In the High profile two of the four end anchors pass it even in still water, and 33 anchors pass it at 5 m.

**Where the joints lie is an estimate.** The surface fixes of the anchors are approximate. With the joints counted from the mapped ends, most offshore anchors lie 10 to 30 m south of their joint, every leg pulls the net south, and in still water the barrier slides about 10 m and the south end pair goes slack. The barrier is therefore drawn 18 m south along its own line (`slide_north_m` in the [route inputs](../data/illustrative-route.json)), where the interior offshore anchors lie opposite their joints on average. Most are then within 5 m and the rest within 15 m, not counting the splayed end pairs. The anchors keep their mapped positions. An error of a few metres in one anchor changes how its neighbours share the load. The second post at each joint is drawn but adds no mass or drag, which would change either by well under 1% of the net's.

[Leg peaks](../data/derived/route/case1-legs.csv) list every mapped anchor position, depth, adjusted rope length and peak load (including per-mooring `net_axial_N`). To override the mapped-anchor rule, list measured legs under `moorings` in the [route inputs](../data/illustrative-route.json) with an ID, side, chainage from the southern end and optional rope, chain and offset lengths, then rerun. All 45 legs are retained in full detail in the [3D viewer](interactive.md#the-bay) with no 100 m monitoring restriction, and tensions on the north and south end lines are permanently displayed alongside Tension (`Optimized` / `High`) and Wave height (`0–5 m`) selectors. Free heave and directional seas are not available along the route.

## The extension

`just extension` solves the 200 m extension for the viewer's six wave heights and two tension profiles, with the barrier off and at 17 angles 5° apart. These runs are the reference for [the live loads in the viewer](#live-loads-in-the-viewer), which no longer plays them back.

| Assumed element | Representation |
| --- | --- |
| Shape | 200 posts at 1 m, straight, hinged to the main barrier's north end. Angles are measured from the direction of its last 50 m. The April 2026 map draws a 197.58 m line at −25°. |
| Shared stretch | The last 250 m of the main barrier is solved again with the extension. Its cut end follows the whole-barrier run at the same waves and tension. |
| Moorings | The 12 mapped extension anchors (`33`–`40` offshore, `64`–`67` inshore) keep their mapped distances along and across the extension and turn with it. Each takes the surveyed depth at its new place. An anchor that would land in under 1 m of water moves in towards its post, to 16 m at the closest. Chains stay 10 m and each rope is sized again for the working pull at that angle. Near the shoreward limit two ropes are under 4 m long, and the lines are then solved with a proportionally finer step. The main barrier's ropes are not retuned. |
| Forcing | The same shoreward current, wind and wave as the whole route. Drag acts square to the net and, with an assumed 0.10 m² of drag area per metre, along it. |
| Shoreward limit | −59°, the first whole degree at which the outer end is shallower than the 0.96 m draft. |

In still water the forces on the extension balance to within about 1% of its drag. Halving the solver's time step moved no peak rope load by more than 0.02 kN in trials of an earlier mooring layout at −58°, −25°, 0° and +20° in 2 m waves. In waves the end lines go slack and snap tight, so peaks at `32`, `63`, `40` and `67` scatter between neighbouring angles, by up to about 6 kN in 2 m waves and 10 kN in 5 m waves. In an earlier trial without drag along the net the scatter was two to three times larger, so those peaks depend on the assumed 0.10 m².

Peak rope loads in kN on the main barrier's north end (`32`, `63`) and the extension's outer end (`40`, `67`):

| Tension and waves | Extension | `32` | `63` | `40` | `67` |
| --- | --- | ---: | ---: | ---: | ---: |
| Optimized, 2 m | off | 17.2 | 12.4 | – | – |
| Optimized, 2 m | −59° | 40.6 | 0.1 | 7.4 | 0.1 |
| Optimized, 2 m | −25° | 29.6 | 0.1 | 24.3 | 15.6 |
| Optimized, 2 m | 0° | 17.2 | 0.2 | 34.7 | 28.6 |
| Optimized, 2 m | +20° | 8.5 | 0.4 | 34.9 | 30.0 |
| Optimized, 5 m | off | 26.5 | 14.8 | – | – |
| Optimized, 5 m | −59° | 62.0 | 0.2 | 6.7 | 0.0 |
| Optimized, 5 m | −25° | 51.9 | 0.2 | 33.0 | 17.7 |
| Optimized, 5 m | 0° | 35.6 | 0.2 | 63.6 | 41.5 |
| Optimized, 5 m | +20° | 24.6 | 0.3 | 54.8 | 45.5 |
| High, 2 m | off | 52.7 | 65.6 | – | – |
| High, 2 m | −59° | 96.5 | 0.2 | 44.9 | 49.5 |
| High, 2 m | −25° | 56.8 | 0.2 | 70.6 | 68.4 |
| High, 2 m | 0° | 23.7 | 9.4 | 83.2 | 79.0 |
| High, 2 m | +20° | 3.5 | 36.1 | 80.2 | 84.2 |
| High, 5 m | off | 62.6 | 68.5 | – | – |
| High, 5 m | −59° | 121.0 | 0.4 | 44.0 | 47.8 |
| High, 5 m | −25° | 79.9 | 0.3 | 76.7 | 69.2 |
| High, 5 m | 0° | 42.7 | 2.7 | 107.6 | 83.1 |
| High, 5 m | +20° | 17.1 | 35.1 | 103.4 | 96.8 |

With the extension on, inshore anchor `63` goes nearly slack in most settings. Turning the extension towards the shore moves load onto anchor `32`, which peaks at the −59° limit in every state. Seaward, the extension's own outer lines carry the most. With the extension off the shared stretch reproduces the whole-barrier peaks within 0.01 kN. These are comparisons between assumed layouts and not design loads.

## Live loads in the viewer

The viewer solves the main barrier and the extension together in the browser, for any current, wind and amount of held sargassum ([loads](../src/barrier/three/loads.js), [build-up](../src/barrier/three/buildup.js)). `just moorings` saves the anchor positions and rope lengths it needs, at every whole degree of the extension. The net, buoys, bridles, drag and waves follow the whole-route equations above, with three changes.

- Net nodes are 2.5 m apart instead of 1 m, with one step of 1/240 s.
- Each mooring is an elastic line whose pull follows from the distance between its ends, its stretch and the bow its own weight puts in it. Drag and inertia of the ropes and chains, and contact with the bed, are left out.
- Current and wind can come from any direction. Drag still acts square to the net and along it. Waves stay regular, 5 s long and straight towards the shore.

A run settles for 60 s and then records one wave period.

| Compared with MoorDyn | Peak rope tension, median error | Largest error |
| --- | ---: | ---: |
| Main barrier, 12 saved wave and tension cases | up to 0.9 kN | 2.7 kN |
| With the extension at −59°, −25°, 0° and +20°, same 12 cases | up to 0.9 kN | 4.2 kN (`63`, High, 4 m) |
| Six new runs with other current and wind directions, uneven blockage and a push from held mats | up to 0.4 kN | 4.9 kN (`80F`, 3 m waves) |

The largest errors are on lines that go slack and snap tight. In the six new runs the three most heavily loaded legs were each within 0.5 kN. Agreement with MoorDyn says nothing about agreement with the sea.

### Sargassum held by the net

Mats drift at the current plus 3% of the wind, and behind the barrier with [the bay's own currents](#waves-and-currents-in-the-bay). Where their paths first meet the net they join a band along it. The flow pushes each mat along the net and friction holds it back, so it slides at the drift speed along the net minus the grip times the drift speed square to it, or stops. Mats leave at a free end and are held in a corner or against the shore. Where the current square to a 10 m stretch of net is above the escape limit, that stretch holds nothing: mats go under it and drift on to the bay. What arrives always equals what is held, has slid off, has gone under and has got past.

| Assumed value | Setting | Basis |
| --- | --- | --- |
| Usual weight of floating mats, for scale and for drifts that miss the bay | 3.34 kg/m² | [Wang et al. (2018)](https://doi.org/10.1029/2018GL078858), wet, open sea |
| Influx with no barrier | 100 m³ a day, adjustable | The owner's entry |
| Share of the sea under mats | 1%, adjustable | Assumed |
| Heaviest floating mat | 150 kg/m² | Assumed, half a metre of loose weed |
| Duration | 24 h, adjustable | The owner's entry |
| Grip of the net | 0.5, adjustable | Assumed. No measurement found |
| Clogged beforehand | 20%, adjustable | The owner's Case 1 entry |
| Weight of loose, drained weed | 300 kg/m³ | The owner's figure. Published values run from about 122 loose to 200–420 piled on beaches |
| Shape of the band | Wedge ten times wider than deep, no deeper than the 1 m draft | Assumed |
| Widest band | 20 m. The rest gets under or over the net | Assumed |
| Current square to the net above which mats go under | 0.35 m/s, adjustable | Assumed. The usual figure for oil booms, also [used for sargassum barriers](https://www.mdpi.com/2077-1312/14/9/803). No measurement for sargassum was found |
| Friction between water and mat | 0.03 | Assumed |

The share of the sea under mats stays as set and the influx sets their weight per square metre: influx × 300 kg/m³ ÷ (share × drift speed × width of the approaching front that would enter the bay with no barrier). The loose density applies on arrival and on the net alike, so the size of the band for a given influx does not depend on it, only its weight. Weed that lands is given as the same loose volume: influx × share that lands on the bay's beach × hours. Drying and packing down on the beach are not calculated. They would need their own, denser value. How tightly weed packs in the water against a net has not been found in print. If it packed at 100 kg/m³ instead, the highest rope peak at 1,000 m³ a day would rise from 26.7 to 29.7 kN in a 0.4 m/s onshore current with 10 m/s of wind, and hardly at all at 100 m³ a day.

The depth of the wedge at the net, as a share of the draft, replaces the blocked fraction b wherever it is larger than the clogging set beforehand. The mat's own push per metre is ½ × 1025 × 0.03 × drift speed² × band width. A sliding mat passes on only its friction along the net. The escape limit is a sharp switch and uses the current alone, not the wind or waves. Real escape would start gradually and depend on the depth of the mat. The surplus from a band that is too wide is not added to the share entering the bay. The mass of the held mat, waves breaking up the band, sinking weed and the shelter it gives are left out. These loads compare settings. They are not design loads.

### Waves and currents in the bay

[The viewer](../src/barrier/three/currents.js) works out steady waves and depth-averaged currents on the charted depths, on a 10 m grid from 150 m seaward of the barrier to the beach. It takes about a second. Tests are in [test_currents.py](../tests/test_currents.py).

- **Waves** march shoreward in five directions within 30° of straight at the shore. They turn with the depth, break ([Janssen & Battjes 2007](https://doi.org/10.1016/j.coastaleng.2007.05.006)) and rub on the bed. The wave height in the menu is taken as the significant height here, while the loads use it for every wave. The period opens at 6.5 s, as on 15 April 2026, and can be changed for the bay alone; the loads keep 5 s. It was 5–8 s in the archive at the times of the photographs, mostly about 6 s. The crests on screen keep the 5 s spacing. The push of broken waves reaches the water a little later, as a roller with a slope of 0.1.
- **White water** is drawn from the energy that breaking takes out of the waves: none up to 6 W/m², then in proportion, all white at 106 W/m². Both figures are fitted to drone photographs of 16 days from May 2025 to April 2026, laid on the map, with waves of 0.7–1.2 m in the weather archive. The photographs show about 8% white on the north reef, 6% on the south reef, none in the gap and 1% behind the reefs. The model gives the same to within a few per cent.
- **Waves on the barrier.** The page states the wave power at the main barrier: wave energy times the speed at which it travels, ρgH²/16 × group speed with H the significant height, averaged along the net. A wave counts as breaking on the barrier where it is taller than the depth allows. The heights of single waves are taken as Rayleigh distributed and the limit is the one used for the surf, about 3 m in the 4.8 m of water at the southern tip, where breaking begins. The first 1 wave in 1,000 breaks there at 8–10 kW/m and 1 in 100 at 14–17 kW/m, whether the period is 5 or 10 s, though the height that brings that power falls from about 2.4 to 1.7 m. These are estimates from the charted depths and a general breaking rule. No photograph with waves above 1.24 m has tested them. Tide, surge, whitecaps from strong wind and any effect of the barrier on the waves are left out, and the mooring loads leave out the blow of a breaking wave. They are not limits for the barrier.
- **North reef crest.** In every photograph with waves the north reef breaks in one line about 30 m wide, 235–430 m along the reach and 195–225 m shoreward. The survey surface slopes smoothly there, from 2.5 to 2 m, on which such waves would not break. The waves and currents use a crest 1.2 m deep in that strip. The depth is inferred: it gives 24% white in the strip against 25% photographed on 11 days, where the survey surface gives 7%. It has not been measured, and the survey data are unchanged. Larger waves are beyond the photographs. There the white share is also held to the waves that break and an assumed six waves' worth of foam, so the outer edge, where only the tallest waves break, is not all white. Taller waves break farther out: with a 6.5 s period the first 5% of white on the north reef lies 205 m shoreward of the barrier at 0.5 m, 195 m at 1 m and 145 m at 1.5 m. In the photographs it moves out in the same way from 0.66 to 1.24 m.
- **Currents** come from that push, the wind (Garratt 1977) and the current along the coast. Drag on the bed grows with the waves' own motion ([Feddersen et al. 2000](https://doi.org/10.1029/2000JC900022)). Its coefficients are assumed from the mapped cover: sand 0.005, seagrass 0.01, algae 0.015, octocorals and rock 0.03, coral 0.05.
- **At the barrier** the current is the one the reader sets, for the loads and the mats alike. Over the next 80 m the solved current takes over. The part of the set current that runs straight at the shore or away from it ends there, because the coast stops it.
- **Mats** also get the wind's 3%, the extra speed of broken crests, and an assumed 0.1 m²/s of spreading by small eddies. They strand in 0.2–0.5 m of water. Those still afloat after 6 hours in the bay count as not landed.
- **Headlands.** The bay begins at the line between the inner corners of its two rocky headlands. Mats that strand on the headlands are counted apart. By the owner's account the surf breaks them up on the rocks, which is what the barrier is meant to bring about. The model does not work out how fast.

No measurement of current in this bay was found. The one check so far is a drone photograph from the owner, taken on 15 April 2026 at 10:38. It shows brown water from weed on the southern beach, with a sharp edge against clear water. Fitted to the coast and the barrier it can be read to about 20 m. The weather archive gives 1.1–1.2 m waves of 6.4 s from 107° and a 4 m/s wind from the east for that hour. With those, the solver brings water in over the shallow ends and out through the deeper middle, as the owner describes, breaks waves on both reefs and headlands and hardly in the middle, and puts the edge of the stained water within 25 m of the photograph at five distances between the beach and the barrier. The current along the coast was chosen to match: 0.2 m/s to the south-west. At 0.1 m/s the edge lies up to about 75 m too far north near the barrier, and with a current to the north-east it leaves the bay on the wrong side. The regional ocean model has a current to the north-west 10 km offshore at that hour, so it cannot stand in for the current at the barrier.

The owner also reports that with no barrier and the usual south-east wind very little lands in the north of the bay. From 135°, the opening setting and the direction the owner gives for the prevailing wind, the solver lands about a fifth on the northern third of the beach, which looks too high. From 115° it lands roughly a tenth. About three weeks of regional model wind from June 2024 lie near 110–120°, too short a record to say what is usual.

The owner puts the last 10 m before the shore at about 1 m deep, shallower than the survey surface. A trial with that strip at 1 m made no measurable change to the surf, the currents or the landing, so the depths are left as they are.

Left out: tides and water level, waves from any direction but straight ahead, waves slowed or steepened by the current, shelter behind the net, layers moving at different speeds, fresh water from the shore, and weed washing off again. The net hangs 1 m into 6–8 m of water, so its effect on the depth-averaged current is taken as small.

## What remains unresolved

The main films prescribe the height of each post at the passing surface. This assumes sufficient flotation and vertical response even at short wavelengths. The optional heave model has no measured response curve. Neither formulation captures post rotation, panel deformation over the height, hydrodynamic net lift, entrained biomass transport, wave inertia force on the screen, second-order drift or transmitted/reflected wave solution. MoorDyn calculates line dynamics and contact with a flat bed. The interactive viewer draws the surveyed bay around the reach as scenery and levels the drawn bed to this depth under the rig. The August 2025 echo-sounded contours put the reach at 7.6–7.7 m and the O3 anchor at about 7.7 m, against the 7.1 m model depth. The pilot's loads still use the flat 7.1 m bed until its runs are repeated. Only the whole-route case reads the 2025 depths. Ambient current and waves act on the screen and mooring buoys and reach the lines through their moving eyes. They are not separately applied to submerged line nodes. SWAN omits current and uses a one-dimensional bed. The imposed current therefore has no effect on dispersion or refraction. Linear kinematics are particularly questionable for the larger, longer waves in shallow water. View these runs as sensitivity experiments.

The [saved scenes](../models/) use the same solver samples as the [3D replay](../reports/replay.html). For the individual waterline films, video frame 1 corresponds to sample 0. In the [36 s combined film](../reports/barrier.html) the waterline shot starts 12 seconds in, immediately after six seconds of the same simulation at the centre post. The final inclusive solver sample is available in Blender and omitted from the MP4. Sargassum fragments, material texture, reflections and short ripples are visual detail. The water mesh check measures numerical reproduction of the specified surface. It cannot establish field accuracy.

A useful calibration dataset would pair verified bottom and surface connections with installed lengths, preloads, chain touchdown, wet rope force–extension data, float displacement, submerged panel area and fouling photographs. Time-align tension on several neighbouring legs with local directional waves, water level and current at the screen. Keep separate time intervals for tuning and checking the response. Installation limits require qualified engineering review of components and direction-dependent anchor resistance.
