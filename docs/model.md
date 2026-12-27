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

[Leg peaks](../data/derived/route/case1-legs.csv) list every mapped anchor position, depth, adjusted rope length and peak load (including per-mooring `net_axial_N`). To override the mapped-anchor rule, list measured legs under `moorings` in the [route inputs](../data/illustrative-route.json) with an ID, side, chainage from the southern end and optional rope, chain and offset lengths, then rerun. All 45 legs are retained in full detail in the [3D viewer](interactive.md#the-bay) with no 100 m monitoring restriction, and tensions on the north and south end lines are permanently displayed alongside Tension (`Optimized` / `High`) and Wave height (`0–5 m` in `0.5 m` steps) selectors. Free heave and directional seas are not available along the route.

## The extension

`just extension` solves the 200 m extension at six whole-metre reference heights from 0 to 5 m and two tension profiles, with the barrier off and at 17 angles 5° apart. These runs are the reference for [the live loads in the viewer](#live-loads-in-the-viewer), which no longer plays them back.

| Assumed element | Representation |
| --- | --- |
| Shape | 200 posts at 1 m, straight, hinged to the main barrier's north end. Angles are measured from the direction of its last 50 m. The April 2026 map draws a 197.58 m line at −25°. |
| Shared stretch | The last 250 m of the main barrier is solved again with the extension. Its cut end follows the whole-barrier run at the same waves and tension. |
| Moorings | The 12 mapped extension anchors (`33`–`40` offshore, `64`–`67` inshore) keep their mapped distances along and across the extension and turn with it. Each takes the surveyed depth at its new place. An anchor that would land in under 1 m of water moves in towards its post, to 16 m at the closest. Chains stay 10 m and each rope is sized again for the working pull at that angle. Near the shoreward limit two ropes are under 4 m long, and the lines are then solved with a proportionally finer step. The main barrier's ropes are not retuned. |
| Forcing | The same shoreward current, wind and wave as the whole route. Drag acts square to the net and, with an assumed 0.10 m² of drag area per metre, along it. |
| Shoreward limit | −59°, the first whole degree at which the outer end is shallower than the 1 m draft. |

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

Mats move with the local surface current plus an adjustable fraction of wind speed (default 3%). The same 1,500 equal-mass lanes approach each angle, with and without the barrier. The upstream front starts at least 650 m from the local origin along the opposing drift direction. This arbitrary start matters in short runs. First contact uses the nominal mapped alignment so an earlier angle or load solve cannot move the next comparison. Drawn mats follow the displaced net. The effective barrier ends at the 200 m tip even at −59°. Grounding of the skirt does not close the remaining gap to the headland.

**Timing and mass.** Every lane supplies wet kg at a constant rate starting at time zero. Only the part released early enough can reach each destination. At first contact the net solver takes over. On each roughly 10 m cell the sliding speed is the local along-net drift reduced towards zero by grip times the absolute normal drift. An upwind mass balance moves at most 80% of a cell per step, with a maximum step of 120 s. Opposing flows can accumulate. Weed leaving an end, crossing the net or spilling out of the assumed 20 m band starts another timed trip from that location. Each through-flow samples eight tracks and each free end 32. These tracks undergo free drift without a second capture. The resulting beach band is weighted by landed mass. A drifting animation shows representative paths, while the totals integrate transport over the chosen interval.

Initial stock plus incoming mass equals final held mass, weed afloat, beach deposits, headland deposits and departures from the study area. Bay entry is a crossing statistic, separate from these final destinations. The denominator is the volume that enters over the same hours without a barrier. An interval can have no denominator, and redirecting weed or releasing an earlier stock can give over 100%. **Keep this build-up** copies signed wet kg per cell for the next steady interval. Reversal releases old stock from the former face. A new interval re-exposes retained weed to leakage. It restarts the upstream supply and excludes weed already afloat or stranded. Removing the extension drops its stock from the comparison. For angle comparisons start empty or with identical stock on the main alone.

**Leakage sensitivity.** The 0.35 m/s setting is an assumed midpoint for normal current on an empty net in calm water. The midpoint is multiplied by 1 − 0.15 E − 0.20 L. E is H/(H + twice the freeboard) × 5 s / period, using local significant height H capped at 0.78 times depth. L is pile depth divided by wetted draft, capped at one. A cubic smoothstep from 75% to 125% of the adjusted midpoint sets the fraction passing. Sliding weed encounters only the incremental probability on entering a leakier cell. Zero disables this mechanism. Overflow can still occur. These coefficients are hypotheses for testing. No sargassum-specific leakage curve was measured.

**Video comparison.** The [four April clips and hourly weather extracts](../data/sources/README.md#april-2026-drone-montage) provide a qualitative check. The 26 April option projects the visible offshore intervals onto the incoming front using relative position along the main line. Half of the flux is placed in those intervals and the rest is uniform. The half weight is assumed. In a 24 h steady test at the regional 26 April hour, main only, no imposed current and default supply, about 31% of simulated held mass lay in the apparent contact intervals, versus 15% for uniform approach. These are two readings from the same oblique frame. This checks spatial consistency only. No independent estimate of speed, angle, leakage, wet mass or tension can be extracted from the edited montage. The four presets retain the user's current, influx and duration.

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
| Normal current at half leakage in calm water | 0.35 m/s, adjustable | Assumed. The usual figure for oil booms, also [used for sargassum barriers](https://www.mdpi.com/2077-1312/14/9/803). No measurement for sargassum was found |
| Friction between water and mat | 0.03 | Assumed |

The influx sets wet mass per covered square metre using the open-bay entry width, speed, cover and loose density. With no heading into the bay the mats take their usual mass per area. The net blockage at each node is the greater of prior clogging and pile depth divided by draft. The mat push per metre is ½ × 1025 × 0.03 × drift speed² × band width. Sliding transmits only the friction-limited along-net part. Mat inertia, breakup, shelter, collection and changes of packing density remain unresolved.

### Water level and scenario loads

**Water level** is an imposed offset of −0.30 to +0.30 m relative to the existing chart. A positive offset deepens the water. The [2025 contours](../data/README.md) take precedence within their footprint. Satellite, filled and extrapolated depths retain their original distinctions. The offset affects the inferred reef crest, wet cells, shoaling, breaking, circulation, mat stranding, tip clearance and scenario load calculation. Mapped land stays land. Drying and inundation of the beach, feedback from the net on currents, and tidal propagation are omitted. The on-screen bed, the 5 s replay and saved route cases retain the original reference. A one to two foot **range** corresponds to roughly ±0.15 to ±0.30 m about the midpoint. The survey-day tide was −0.11 to +0.17 m, with roughly 0.2 m uncertainty in depth reference.

Treat level and current separately. The [Puerto Morelos series](../data/metocean/puerto_morelos_uhslc860_sample_2012_jun.csv) has a median daily range of 0.173 m across 26 complete UTC days. It is a different site and datum. [Rutten et al.](https://doi.org/10.1029/2021JC017636) observed wave-driven circulation modulated by tidal phase there. The sign and size of this effect at Half Moon Bay need [local measurements](field-plan.md). Use total current at the barrier, including any observed tidal component, without double counting.

**Scenario peaks** are a second whole-route calculation. They use the same assumed mooring layout and component equations as the live replay. Anchor depths change with the selected level while the rope and chain lengths stay fixed. At each post the bay grid supplies bulk current, root-mean-square wave height and energy-weighted direction. The transition to solved current uses the same 80 m blend as drift, excluding extra surface transport by broken crests. One regular wave of that RMS height represents local mean energy. Its dispersion relation uses the node depth and selected period, with phase integrated along the net and buoy forcing taken at the attached station. Height is capped at 0.78 times depth and immersed net drag area is bounded by water depth. After at least 60 s settling, the solver records one period at 240 Hz. Maxima for eye, bed, upper and lower bridle and combined net can occur at different times. Cycle displacement reports residual motion between endpoints. The comparison with MoorDyn above applies to the reference cases only.

The regular wave omits extreme crests and impact loads. Possible bed contact is flagged, without a contact force law. The solution estimates forces. Material stresses, fatigue life, holding capacity and breakage remain unknown. The [reference levels](../data/limits.json) have no verified operating margin. A 6 tonne-force anchor value is undocumented and the 16 tonne-force catalogue figure combines two ropes with unknown load sharing. Do not use either as a removal trigger.

**Reproducible sensitivities.** `direnv exec . just verify-three` runs [the transport checks](../scripts/check_transport.cjs). In an illustrative 24 h run with 1 m shoreward waves, 6.5 s period, 4 m/s east wind and 0.2 m/s current towards 215°, changing level alone from −0.15 to +0.15 m changed the entry ratio at 0° from 7.8% to 10.8%. At reference level, changing only the along-barrier current by −0.03 and +0.03 m/s gave 11.4% and 8.2%. These perturbations test sensitivity, without estimating a local tidal current. At −25° the model gave less than 1% entry in this set. This single weather pattern cannot establish an optimum. Small differences also depend on the sampled tracks and the estimated shape of the reef.

**Comparing the 200 m extension.** Run `direnv exec . just angle-study 5` to rebuild the [interactive report](../reports/angle-study/extension.html) and two CSVs in `reports/angle-study` with five workers. The [study](../scripts/extension_study.cjs) uses the viewer equations unchanged. It compares no barrier, main only and each whole degree from −59° through +20°. The objective is minimum mean loose m³ on the beach after 24 hours, starting empty. Each of 12 wind and wave profiles is crossed with five imposed currents with equal weight. Regional hours are held steady. No probabilities or tidal phase are inferred. The viewer's nominal 100 m³/day refers to unobstructed bay entry. With nearly tangential transport the full front can be very large, particularly on 11 December. Inspect the front and the open controls before interpreting stock or loads.

The 72 changes to six reference cases and 24 extra current combinations are separate sensitivities. For the April 15 northeast sensitivity, average a 5 × 5 grid including the original case before giving it one of the 60 weights. The fitted photograph itself used southwest flow. For 22 angles and main only the study also computes scenario peaks on assumed moorings with the optimized profile. Force columns are blank elsewhere. No capacity limits enter the transport ranking. The [report builder](../scripts/angle_report.cjs) verifies mass balance and agreement of the two runs at shared angles.

### Wind history and offshore wave inputs

The default Automatic mode uses an empirical estimate of boundary significant height (m), mean period (s) and incoming bearing (degrees clockwise from true north). Manual cases continue to specify their own inputs. Historical mode reads the same UTC hour of 10 m wind and offshore waves from the [source records](../data/README.md#weather-waves-water-level-and-currents). Of 17,544 hours, 16,712 have incoming wave bearings in the existing 87–167° range. The remaining 832 hours are excluded from matching and the angle study. Historical stepping stops before an excluded hour. The static archive needs no network connection.

For automatic waves we find the 100 closest eligible wind histories. Convert wind from speed and bearing to a two-component vector in m/s. The squared distance is the present vector difference squared plus the average squared difference of the two preceding vector means over the full duration and its most recent half, rounded up. Duration ranges from 1 to 48 hours. The target speed over this history stays constant, increases linearly from zero or falls linearly from 5 m/s above the present wind. Target direction stays fixed. Each neighbor gets weight proportional to 1/(0.5 + squared distance) in these units. The estimate uses weighted mean height and period and a circular mean bearing weighted by wave height squared as well as proximity. A warning flags a weighted root mean square vector mismatch above 2 m/s or a present vector mismatch above 2 m/s for the best match. This similarity rule is an engineering assumption, especially uncertain in rare storms. It does not extrapolate wind growth beyond the sample.

By default each match uses the archived total sea, including swell. With replacement swell, only the wind-sea partition is retained. Combine squared significant heights, take the square root for Hs, and weight period and the directional unit vectors by the two squared heights. This reduces mixed seas to one representative incident train. Out-of-sector combined bearings are clipped and flagged. Neither crossing seas nor individual wave impacts are resolved. The 10th and 90th weighted percentiles indicate spread among the matches. They are not calibrated bounds.

A [held-out check](../scripts/weather_validation.cjs) using only 2024 neighbors with the default 12-hour steady assumption compared 353 eligible 12:00 UTC hours in 2025. Mean absolute discrepancies against the offshore model were 0.156 m, 0.60 s and 4.86°. The central range covered 69.7% of those hours. At the 11 hours with at least 1.5 m waves the average estimate was 1.68 m versus 1.85 m in the source. This checks model agreement, without field validation. Do not use the automatic estimate for a removal decision.

Automatic and historical Hs replace the incident height in the wave solver and the regular replay. The bay and the separate scenario peaks use the chosen period and bearing. The replay retains the reference 5 s period and shoreward direction. The wind also continues to drive water and mats. The current, water level, duration of mat arrival and initial stock are independent controls. The hours are successive steady cases, without automatic transfer of stock, wave energy or current. No change to rigging, material properties or verified capacities is implied.

### Live forecast inputs

[Live mode](../reports/three.html?waves=live&view=bay) matches Open-Meteo atmospheric and marine values by UTC valid hour. The browser uses its clock to select the current hour plus a lead of 0–72 h. Forecast wind at 10 m (m/s), subject to the HMB Fortuna substitution below, and total offshore significant height (m), mean period (s) and bearing replace the automatic estimate. Wind and wave bearings describe the direction of origin clockwise from north. Gusts are informational. The incident sea already includes the displayed swell. The replay keeps its regular 5 s cycle. Each hour is a steady scenario with the user's influx, duration and initial stock.

The offshore surface current (km/h divided by 3.6, bearing towards) stands in for total flow at the barrier. The regional model includes tidal flow. No second tidal velocity is added. Offshore sea level includes tides and other variations. Without a measured chart datum offset, the assumed water level adjustment in metres is the selected height minus the mean of the 24 complete hours preceding the retrieval hour. The same baseline applies to all leads in that download. A new retrieval can change the baseline. This proxy cannot resolve tidal exchange through local reef gaps. Measured current and water level can override the forecasts independently.

Wind speed above 25 m/s, height above 5 m, periods outside 2–20 s or wave bearings outside 67–187° make an hour unavailable. Within 20° of the solver sector, outlying bearings are limited to 87–167° with a warning. The 20° tolerance is an assumption. Missing or invalid inputs are never interpreted as calm weather. If the current exceeds 2 m/s, the absolute level change exceeds 0.30 m, or either calculation lacks data, that input falls back to its previous setting with a warning. Missing wind or wave inputs revert the scenario to reference conditions. Loads remain illustrative and have no validated failure or removal threshold.

### HMB Fortuna wind observations

The station owner places [HMB Fortuna, Akumal](https://ambientweather.net/dashboard/07445adc3bf5a93ff511f0edaf26471b) near the midpoint of the bay’s shoreline, approximately 15 m from the waterline. The reported sensor height is about 5 m. The height reference remains unconfirmed.

The owner reports open exposure toward the sea except for one palm to the right when facing offshore. The owner identifies the camera heading in the annotated Fortuna PLAYA photograph (IMG_2480.JPG, camera date 28 February 2026) as southeast (135°). The north reference is unspecified. The marked station is near the left edge of the frame. The camera heading alone cannot establish the palm’s compass bearing or angular width from the sensor. Winds arriving through the crown may be disturbed. No directions have been excluded or corrected.

At lead zero, Live substitutes the latest eligible HMB Fortuna speed and wind-from bearing for the model wind when a complete Open-Meteo frame is available. The measured wind drives surface drift, bay flow and scenario loads. The wave height, period, direction, offshore current and water level retain their separate sources. The reported gust is for display only. Each snapshot supplies steady forcing for the chosen drift interval. It does not predict that the observation will last that long.

The wind at roughly 5 m is used directly, including in the default 3% windage term originally referenced to 10 m wind. This is an uncalibrated approximation. Use the forecast comparison to test sensitivity. Compare simultaneous wind speeds and directions by sector. [Wind height adjustments](https://www.ndbc.noaa.gov/faq/adjust_wind.shtml) depend on exposure and atmospheric conditions. No fixed multiplier has been applied. Use the [field checks](field-plan.md#hmb-fortuna-wind-exposure) to assess whether readings represent wind at the barrier.

### Recurring offshore patch at Fortuna

The owner reports that a patch sometimes remains in the same place on the right of the seaward view under certain wind and current conditions. The [28 February 2026 record](../data/site/fortuna-2026-02-28.json) identifies the offshore streak separately from the brown material at the waterline. The single image establishes presence only. Its position relative to the reef and barrier is unknown.

Assuming the camera read Akumal time, 12:14:56 corresponds to 17:14:56 UTC. At the nearest hour the [archived model fields](../data/README.md#fortuna-offshore-patch) give 10 m wind of 4.14 m/s from 137° and surface current of 1.0 km/h toward 31°. The current grid point is about 11 km offshore. The viewer adds 3% of the downwind velocity to that current. For a freely drifting mat in the uniform offshore region this gives 0.334 m/s toward 010°, or about 200 m in ten minutes if steady. The adjacent hours give 203 m and 198 m. Run `direnv exec . node scripts/fortuna_patch.cjs` to repeat this check.

The same rule gives zero drift with a hypothetical current of 0.124 m/s toward 137°. Applying that current everywhere would stop the entire offshore supply. It cannot explain localized retention alongside moving mats. Alternatively, a persistent outline could form where floating material collects and leaves continuously. [Track the patch and its contents separately](field-plan.md#fortuna-offshore-patch) before fitting spatially varying currents or changing the extension study. This check leaves the flow, barrier and load calculations unchanged.

### Weather-weighted extension study

Run `direnv exec . just season-study` to regenerate the [interactive report](../reports/angle-study/weather.html) and the [case table](../reports/angle-study/weather-cases.csv). Each selected hour uses its original paired wind and waves directly, independent of the automatic estimate. Group the eligible hours into Hs bands below 0.6, 0.6–1, 1–1.5, 1.5–2 and at least 2 m. Use 5, 10, 9, 5 and 3 representatives respectively. Within each band, iteratively assign to the nearest representative and use the actual hour closest to each cluster mean. Distance scales are 0.25 m height, 1.25 s period, 20° incoming bearing and 3 m/s per wind component. The initial seeds start at the first hour and repeatedly select the most distant hour from the existing set. Cluster size sets the weather weight. No estimate of year-to-year variability is implied.

Cross each representative with five equally weighted hypothetical currents, the same as the original study. Use the inferred crest, zero level offset, optimized tension on assumed moorings, uniform approach, 3% windage, 0.5 grip, 0.35 m/s escape midpoint and a 100 m³/day target for 24 hours starting empty. Repeat the five currents at three June 2024 storm snapshots a day apart and at the highest modeled offshore Hs in the archive. These four checks have zero weight in the mix. The CSV lists each hour's weight before equal weighting over currents. The ranking minimizes mean beach volume across all 80 angles. The leave-one-pattern-out test removes all five currents for that cluster and renormalizes. This tests sampling sensitivity, not model accuracy.

For the main line and the shortlisted angles, a second run repeats transport and solves the forces. The report verifies mass balance and identical transport outputs for matching cases. Hinge comparisons use the larger peak on either end leg at the main barrier's north node, separately for bed reaction and eye rope tension. They are not connector stresses. Breaking bands count cases with a modeled threshold reached anywhere on the alignment. The estimated hours, currents, mat supply, bathymetry and assumed moorings do not establish failure probabilities or operating limits.

### Waves and currents in the bay

**Breaking zones.** The viewer samples the existing depth-limited wave probability at every 2.5 m solver station on the nominal active alignment. Each 10 m interval takes its highest sampled probability, including the final endpoint in the last interval. Adjacent intervals in the same band merge within each part. A zone's depth, significant wave height and power come from the same 10 m grid cell as its peak probability. Occasional starts at 0.1% and frequent at 1%. Positions drawn over the moving net follow the corresponding distances along it. The kW/m number stays the main-line mean for a consistent comparison across angles. The onset estimates in Conditions apply to that main line alone.

**Red markers.** Independent scenario maxima for each mooring component and the global maximum of combined axial force at its peak net span are compared to the configured references in newtons. The net warning shows the worst span. The scenario solver records its 240 Hz peaks separately from the replay. No threshold is inferred for an unset component. Displaying the comparisons does not change the loads, wave equations, assumed rigging or boundary conditions.

[The viewer](../src/barrier/three/currents.js) works out steady waves and depth-averaged currents on the charted depths, on a 10 m grid from 150 m seaward of the barrier to the beach. It takes about a second. Tests are in [test_currents.py](../tests/test_currents.py).

- **Waves** march shoreward in five directions within 30° of the selected incident direction. They turn with the depth, break ([Janssen & Battjes 2007](https://doi.org/10.1016/j.coastaleng.2007.05.006)) and rub on the bed. The input significant height comes from the selected wave mode or an April preset. The replay uses this height for every wave. The manual default period is 6.5 s, as on 15 April 2026, and changes both the bay and the separate scenario peaks. It was 5–8 s in the archive at the times of the photographs, mostly about 6 s. The crests on screen keep the 5 s spacing. The push of broken waves reaches the water a little later, as a roller with a slope of 0.1.
- **White water** is drawn from the energy that breaking takes out of the waves: none up to 6 W/m², then in proportion, all white at 106 W/m². Both figures are fitted to drone photographs of 16 days from May 2025 to April 2026, laid on the map, with waves of 0.7–1.2 m in the weather archive. The photographs show about 8% white on the north reef, 6% on the south reef, none in the gap and 1% behind the reefs. The model gives the same to within a few per cent.
- **Waves on the barrier.** The page states the wave power at the main barrier: wave energy times the speed at which it travels, ρgH²/16 × group speed with H the significant height, averaged along the net. A wave counts as breaking on the barrier where it is taller than the depth allows. The heights of single waves are taken as Rayleigh distributed and the limit is the one used for the surf, about 3 m in the 4.8 m of water at the southern tip, where breaking begins. The first 1 wave in 1,000 breaks there at 8–10 kW/m and 1 in 100 at 14–17 kW/m, whether the period is 5 or 10 s, though the height that brings that power falls from about 2.4 to 1.7 m. These are estimates from the charted depths and a general breaking rule. No photograph with waves above 1.24 m has tested them. Time-varying tide and surge, whitecaps from strong wind and any effect of the barrier on the waves are left out, and the mooring loads leave out the blow of a breaking wave. They are not limits for the barrier.
- **North reef crest.** In every photograph with waves the north reef breaks in one line about 30 m wide, 235–430 m along the reach and 195–225 m shoreward. The survey surface slopes smoothly there, from 2.5 to 2 m, on which such waves would not break. By default the waves and currents use a crest 1.2 m deep in that strip. Select **North reef · chart depths alone** to test the unmodified chart in the same weather. The depth is inferred: it gives 24% white in the strip against 25% photographed on 11 days, where the survey surface gives 7%. It has not been measured, and the survey data are unchanged. Larger waves are beyond the photographs. There the white share is also held to the waves that break and an assumed six waves' worth of foam, so the outer edge, where only the tallest waves break, is not all white. Taller waves break farther out: with a 6.5 s period the first 5% of white on the north reef lies 205 m shoreward of the barrier at 0.5 m, 195 m at 1 m and 145 m at 1.5 m. In the photographs it moves out in the same way from 0.66 to 1.24 m.
- **Currents** come from that push, the wind (Garratt 1977) and the current along the coast. Drag on the bed grows with the waves' own motion ([Feddersen et al. 2000](https://doi.org/10.1029/2000JC900022)). Its coefficients are assumed from the mapped cover: sand 0.005, seagrass 0.01, algae 0.015, octocorals and rock 0.03, coral 0.05.
- **At the barrier** the current is the one the reader sets, for the loads and the mats alike. Over the next 80 m the solved current takes over. The part of the set current that runs straight at the shore or away from it ends there, because the coast stops it.
- **Mats** also get the selected wind fraction (initially 3%), the extra speed of broken crests, and an assumed 0.1 m²/s of spreading by small eddies. They strand in 0.2–0.5 m of water. Those still afloat after 6 hours in the bay count as not landed.
- **Headlands.** The bay begins at the line between the inner corners of its two rocky headlands. Mats that strand on the headlands are counted apart. By the owner's account the surf breaks them up on the rocks, which is what the barrier is meant to bring about. The model does not work out how fast.

No measurement of current in this bay was found. The one check so far is a drone photograph from the owner, taken on 15 April 2026 at 10:38. It shows brown water from weed on the southern beach, with a sharp edge against clear water. Fitted to the coast and the barrier it can be read to about 20 m. The weather archive gives 1.1–1.2 m waves of 6.4 s from 107° and a 4 m/s wind from the east for that hour. With those, the solver brings water in over the shallow ends and out through the deeper middle, as the owner describes, breaks waves on both reefs and headlands and hardly in the middle, and puts the edge of the stained water within 25 m of the photograph at five distances between the beach and the barrier. The current along the coast was chosen to match: 0.2 m/s to the south-west. At 0.1 m/s the edge lies up to about 75 m too far north near the barrier, and with a current to the north-east it leaves the bay on the wrong side. The regional ocean model has a current to the north-west 10 km offshore at that hour, so it cannot stand in for the current at the barrier.

The owner also reports that with no barrier and the usual south-east wind very little lands in the north of the bay. From 135°, the opening setting and the direction the owner gives for the prevailing wind, the solver lands about a fifth on the northern third of the beach, which looks too high. From 115° it lands roughly a tenth. About three weeks of regional model wind from June 2024 lie near 110–120°, too short a record to say what is usual.

The owner puts the last 10 m before the shore at about 1 m deep, shallower than the survey surface. A trial with that strip at 1 m made no measurable change to the surf, the currents or the landing, so the depths are left as they are.

Left out are time-dependent tides, waves slowed or steepened by the current, shelter behind the net, layers moving at different speeds, fresh water from the shore, and weed washing off again. The net hangs 1 m into 6–8 m of water, so its effect on the depth-averaged current is taken as small.

## What remains unresolved

The main films prescribe the height of each post at the passing surface. This assumes sufficient flotation and vertical response even at short wavelengths. The optional heave model has no measured response curve. Neither formulation captures post rotation, panel deformation over the height, hydrodynamic net lift, entrained biomass transport, wave inertia force on the screen, second-order drift or transmitted/reflected wave solution. MoorDyn calculates line dynamics and contact with a flat bed. The interactive viewer draws the surveyed bay around the reach as scenery and levels the drawn bed to this depth under the rig. The August 2025 echo-sounded contours put the reach at 7.6–7.7 m and the O3 anchor at about 7.7 m, against the 7.1 m model depth. The pilot's loads still use the flat 7.1 m bed until its runs are repeated. Only the whole-route case reads the 2025 depths. Ambient current and waves act on the screen and mooring buoys and reach the lines through their moving eyes. They are not separately applied to submerged line nodes. SWAN omits current and uses a one-dimensional bed. The imposed current therefore has no effect on dispersion or refraction. Linear kinematics are particularly questionable for the larger, longer waves in shallow water. View these runs as sensitivity experiments.

The [saved scenes](../models/) use the same solver samples as the [3D replay](../reports/replay.html). For the individual waterline films, video frame 1 corresponds to sample 0. In the [36 s combined film](../reports/barrier.html) the waterline shot starts 12 seconds in, immediately after six seconds of the same simulation at the centre post. The final inclusive solver sample is available in Blender and omitted from the MP4. Sargassum fragments, material texture, reflections and short ripples are visual detail. The water mesh check measures numerical reproduction of the specified surface. It cannot establish field accuracy.

A useful calibration dataset would pair verified bottom and surface connections with installed lengths, preloads, chain touchdown, wet rope force–extension data, float displacement, submerged panel area and fouling photographs. Time-align tension on several neighbouring legs with local directional waves, water level and current at the screen. Keep separate time intervals for tuning and checking the response. Installation limits require qualified engineering review of components and direction-dependent anchor resistance.
