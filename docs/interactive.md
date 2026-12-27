# From the simulation to a still

[Open the waterline](../reports/three.html?case=case1&view=surface&frame=89) with the `reports/assets` folder in place. A browser with WebGL 2 can run the viewer directly from a checkout. The [Canvas replay](../reports/replay.html) is available for older devices.

## Trace a connection

For a quick comparison, open [Buoy eye](../reports/rigging.html#buoy) and choose **Hide buoy body**. The two Blender stills have the same frame and camera. Zoom and pan to inspect the shared pin. The switch retains the magnification and position.

1. In **Connections**, select O3. The other mooring near the 50 m post is I1, on the opposite side of the net.
2. In **Layers**, choose **Only O3 mooring**, then switch off **Water** and **Buoy bodies**. [Open this view directly](../reports/three.html?case=case1&view=rig&leg=O3&frame=89&water=2&solo=1&hide=buoys). The upper line runs from the post top to the upper pin. The lower line runs from the post foot to the lower pin, which also takes the mooring rope.
3. Leave **Buoy eyes & pins** visible. Hide one bridle at a time to see that both end at the same eye as the rope. Switch off **Post floats** to check how the net meets the shaft. Use **Show all** to restore the hidden parts.
4. Pick an upper tie, lower tie, rope, anchor, or top + bottom 16-ton longitudinal lines to plot its recorded force. The chart always refers to the complete model. Hiding a line does not remove its force or recompute the sea state.
5. Choose [**Pan**](../reports/three.html?case=case1&view=surface&frame=89&drag=pan) and drag with one finger or the left mouse button to move the view without rotating it. **Orbit** rotates around the target. Shift-drag temporarily switches modes. Right-drag or a two-finger drag pans in either mode. Double-click to centre a point. Pinch, scroll or use **− / +** to zoom. **Recenter** restores the camera preset while keeping the frame and layers.
6. **Share view** saves the frame, layers, camera, drag mode, mooring, water and display settings in the link. **Blender still** uses the same camera position and target.

Press P for Pan or O for Orbit. Move the camera with W A S D or Shift + arrows. Use + and − to zoom and Home or R to recenter. Space toggles playback. The left and right arrows step one sample at a time.

A [peak excerpt](../reports/three.html?case=c-29&view=rig) opens at the saved frame nearest its strongest 240 Hz rope load, with that rope selected. **Peak pull** finds the selected component's highest 24 Hz sample within the clip. The nearest frame can differ from the numerical peak by half a frame. The [comparison study](limits.md) describes the assumptions behind the reference loads.

A [release replay](../reports/three.html?case=release-current) opens on the full reach with the loads coloured. The list beside the plot jumps to each release. The plot marks every release and the comparison load. A released leg turns grey and its bed fitting red. [The assumptions](limits.md#if-an-anchor-lets-go) explain why this is a what-if and not a prediction.

## Colour by load

In **Layers**, **Colour by load ÷ comparison** draws each member in a colour for its present force divided by a comparison load. The scale runs from teal through yellow at 50% and orange at 80% to red just below 100%. A member at or above its comparison turns magenta and thicker. The key under the view tabs names the most loaded member in the current frame, and each mooring label in **Full reach** shows its anchor's share. [Open the first crossing of the shoreward-current path](../reports/three.html?case=anchor-current-above&view=reach&load=1&frame=84).

| Member | Force | Comparison |
| --- | --- | --- |
| Bed fitting, chain and mooring rope | Resultant at the bed fitting | 58.84 kN, the unverified anchor estimate |
| Both net edge lines | Largest net tension along the reach | 156.91 kN, the catalogue strength of both longitudinal ropes together |
| Mooring rope, once a value is entered | Tension at the buoy eye | None on record |
| Upper and lower tie, once a value is entered | Tension in that tie | None on record |

All 45 moorings in the whole-barrier case carry their full bridle, rope, anchor and longitudinal-line tension histories.

Edit any value in the panel, or clear it to leave that member in its natural colour. With no rope value the rope follows the anchor share of its leg. The plot draws the comparison for the selected force. **Share view** keeps the setting as `load=1` and any edited values as `ref=` in kN, in the order anchor, net, rope, tie.

The colours compare simulated forces with [reference loads that are not ratings](limits.md#what-the-reference-loads-mean). Magenta marks a crossing of the entered number. It does not show that a part breaks. Only the [release replays](limits.md#if-an-anchor-lets-go) let anything go, and only anchors.

## The bay

[**Bay**](../reports/three.html?case=case1&view=bay&frame=89) pulls back to the reef, lagoon and shore around the modelled reach. Across the bay and the reef slope the bed follows the echo-sounded contours of the August 2025 survey. Beyond them it follows the CONABIO satellite depths. It is coloured by CONABIO's mapped benthic cover. The land uses the Sentinel-2 image, muted Copernicus relief and OpenStreetMap coast, buildings, roads and pools. The mapped barrier route and its 68 surface GPS marks are drawn at the waterline. The line is left open where the simulated screen stands.

Click or tap the ground to read its depth, seabed cover, latitude and longitude, and whether that cell comes from the 2025 survey or the satellite, is interpolated across a gap, is land or is drawn past the satellite's optical limit. The note under the chart gives the surveyed depth at the selected anchor beside the level depth used for the loads.

**Layers** adds a **Survey** group, off by default: 1 m depth contours, the echo and laser soundings, and a hatch over unsurveyed bed. [Open the survey view](../reports/three.html?case=case1&view=bay&frame=89&water=2&show=contours,soundings,coverage). **Level the bed under the rig** flattens the drawn bed to the model depth around the reach so the anchors sit on it. Switch it off to see the surveyed bed beneath the same rig. Links carry these choices as `show=` and `level=0`.

[**Whole barrier · Case 1**](../reports/three.html?case=route-case1&view=bay&frame=89) (a fixed 2 m manual case) replaces the mapped main barrier with one contiguous 750 m Okean-Net barrier (including the southern `Line 20` section, with the 200 m northern extension as a switchable part) rendered end-to-end with matching 18 mm mesh weave, 1 m vertical posts, double post floats and both continuous 16-ton rated top and bottom longitudinal tension lines. Use the **Tension** dropdown (`Optimized` [default: 25 kN longitudinal / 0.4 kN inshore pretension, keeping all 45 ropes lifted clear of the bed] vs `High` [100 kN / 5 kN]) and the **Wave height** dropdown (`0 m` to `5 m` in `0.5 m` increments, built by `just route` and `just route-waves`) in the viewer header to compare profiles while keeping your camera view and selected mooring. It sits on a smooth, slightly offshore-convex whole-barrier alignment centered between all 45 distinct anchors from the April 2026 `HMB Barrier Anchors` layer (31 offshore and 14 inshore, each tied to a doubled post at a 25 m joint, with fixed 10 m chains and stretch-adjusted ropes, including 3D-aligned end V-tensioners on anchors `32`/`63` at the north end and `79F`/`77F` at the south end). All 45 moorings are fully rendered, selectable, plottable and annotated with live on-scene tension callouts, and tensions on the north (`32`, `63`) and south (`79F`, `77F`) end lines are permanently displayed in the viewer. These legs rest on the surveyed bed, so the drawn bed is not levelled for this case. The [model notes](model.md#the-whole-mapped-route) list the assumptions.

Whole-barrier cases show **drifting sargassum**, switched on and off by the **Sargassum** button under the case name or the Sargassum layer. Drag round either rose to turn its arrow, and use **−** and **+** under it to change the speed. **Conditions**, or a tap on either rose, opens sliders for the speed and direction of both. Wind moves the mats everywhere, initially at an assumed 3% of its speed. The current you set is the one at the barrier. Behind the barrier the mats follow the bay's own currents, which the browser works out from the waves, the wind and that current. **Current arrows** in **Layers** shows them. The viewer opens with automatic waves, an 8 m/s wind from the south-east sustained for 12 hours, no imposed current and the main barrier alone. The owner judges that the sargassum moves as it should outside the barrier with the wind alone. In the 15 April 2026 drone photograph's hour the wind was 4 m/s from the east, and the current fitted to the edge of the stained water is 0.2 m/s towards the south-west (`current=0.2,215&wind=4,90`). **Period** changes bay waves, currents and the separate scenario peaks. The replay keeps its five-second wave. The roses in the upper corners turn with the camera, so each arrow points the way the water or air moves on screen. Current is named by where it flows to and wind by where it blows from. Links carry the settings as `current=speed,direction` and `wind=speed,direction`.

Mats that meet the barrier or its extension slide along whichever face they meet, slowed by friction with the net, and leave at the end or where the net turns away. Where the flow presses them on too squarely they stay, and the held band widens with the time and amount set. The **Escapes** setting controls a gradual leakage curve for each 10 m stretch. Wave exposure and a thicker pile lower the assumed midpoint. Mats that reach the beach strand there, and a band along the waterline shows the loose volume that would land in the hours set. That band is drawn at an assumed 0.3 m deep and up to 15 m wide. Nothing washes back out. The drift plays at real speed and the button under the case name speeds it up 10 or 60 times. The paths inside the bay curve with the currents.

**The mooring loads follow these conditions.** The browser solves the whole barrier again after every change of current, wind, sargassum, wave height, tension or extension, with a separate calculation for scenario peaks. The line under the case name states the conditions, and the readings fade while a new result is on its way. **Conditions** also sets the average sargassum influx in m³ per day, the share of the sea under mats, how long the drift has lasted, how hard the net grips the mats, how much of the net is clogged beforehand, and the normal current at half leakage in calm water. It reports the loose volume that met the net, that it holds now, and that slid off, went under or got past, with the held weight in tonnes. Links carry these as `influx=` and `sea=arriving,hours,grip,clogged,escapes,period,windage,from,level`. **Use the Case 1 storm** sets the owner's 1.5 m/s current and 15 m/s wind straight at the shore on a net 20% blocked. The opening conditions are assumed everyday ones and give much lower loads than that storm. [The model notes](model.md#live-loads-in-the-viewer) describe the solver, its assumed values and how closely it follows MoorDyn. The camera button's Blender render still uses the saved storm for whole-barrier cases.

**Influx** is the volume of loose, drained weed, at 300 kg/m³, that would enter the bay in an average day with no barrier. **Arriving** is the share of the sea under mats, drawn to scale, and stays as set at every influx. The influx sets the weight of those mats, and with it the build-up drawn on the net and its load. The panel states about how much still enters with the barrier. Mats are taken as no heavier than 150 kg/m², so a weak or glancing drift can bring only so much, and the panel says how much. A drift that misses the bay brings none, and mats of the usual weight pass by. An influx of 0 clears the sea. The opening 100 m³ a day and 24 hours are the owner's choices, and 1% of the sea is assumed. Small mats are drawn larger from far away so they stay visible.

**None**, **Main** and **+ Ext.**, between the current and wind roses, set what is in the water. **None** takes the whole barrier away, with its moorings and loads, and shows the amount reaching shore within the chosen interval. **+ Ext.** adds the 200 m barrier at the north end, and its slider sets the angle from the main barrier: 0° in line, minus towards the shore, plus out to sea. It runs from −59°, where the foot of the net touches the bed at its outer end, to +20°, and opens at −25°, the angle drawn on the April 2026 map. Its 12 moorings are laid out again at every angle and can be selected, plotted and inspected like the others. Links carry the angle as `ext=` and the switch as `hide=barrier` or `hide=extension`. [The model notes](model.md#the-extension) describe the solver.

**% enters bay** compares volume across the bay mouth to the open bay in the same time window. **Where the weed went** lists the destinations including weed still travelling. **Keep this build-up** starts the next interval with held weed only. Use **Start empty** before comparing different installations. The volume reaching the beach with and without the extension appears together under **Conditions**.

**Approach and weather** offers [four regional April hours](../reports/three.html?case=route-case1-h1&view=bay&april=4&rows=april&ext=-25) and an optional streak pattern interpreted from 26 April. Drift sets the percentage of wind speed added to the current. Set the current independently. **Water level** is a steady offset above the chart reference. Repeat a case at low and high water, then change current separately. Switch **North reef** between chart depths alone and the 1.2 m crest inferred from breaking waves. The period, direction and level affect **Scenario peaks**. The plotted replay uses its own five-second shoreward wave at reference level. The new peaks use an energy-equivalent wave and an assumed layout. Read the [limits of this comparison](model.md#water-level-and-scenario-loads) and [field plan](field-plan.md) before interpreting results.

The charted depths and seabed cover feed the bay's waves and currents, and the drift. The rest of the scenery feeds no calculation. Building heights, vegetation, gap fills, the offshore slope and land relief are indicative. In the whole-barrier cases the height of the waves over the bay, the way their crests bend and where they break come from [the solved waves](model.md#waves-and-currents-in-the-bay). The shapes of the breakers, the foam, the wash on the beach and the spray on the rocks are drawn for appearance. In the other cases the sea outside the saved wave field is one depth-limited swell train.

### Wind and waves

Open **Conditions → Weather source** on the [whole barrier](../reports/three.html?waves=auto&view=bay).

- **[Live](../reports/three.html?waves=live&view=bay)** checks the latest HMB Fortuna wind snapshot every two minutes and Open-Meteo every 15 minutes while the tab is visible. Select **Live** in the toolbar to open the weather panel. Slide from the current hour through +72 h or tap a shortcut. Times are local to Akumal. “Fetched” gives the time the browser received data. Shared links follow the selected number of hours ahead, so later visits can show a different forecast.
- **Automatic** uses current wind speed and direction, a 1–48 hour history and a developing, steady or easing trend. The middle 80% of similar offshore model hours illustrates spread. Poor matches are flagged. Use the swell menu to replace background swell with your own height, period and bearing.
- **Manual** keeps wind and waves independent. Picking a numeric height in the header or a specific saved case enters this mode. The first height option returns to automatic. Legacy case links keep their reference waves.
- **Historical** loads paired offshore hours. Try the [June storm](../reports/three.html?waves=history&hour=2024-06-18T03:00&view=bay&ext=-25), choose a whole hour in UTC or play through consecutive hours. Wind edits leave the archive. Play stops if a wave direction falls outside the solver sector. Each hour stands alone with the selected current, drift duration and starting stock. Playback does not evolve the inventory from hour to hour.

The reported Hs is the significant height at the seaward boundary. The solver estimates waves at the barrier from it. The separate animated replay uses the same input height in a regular five-second cycle. Link sharing preserves wave mode, wind history, custom swell and the selected archive hour as applicable. See the [weather-weighted angle comparison](../reports/angle-study/weather.html).

### Using forecast conditions

**Now** uses [HMB Fortuna](https://ambientweather.net/dashboard/07445adc3bf5a93ff511f0edaf26471b) station wind when a fresh reading and a usable forecast are available. Check the source and observation time above the wind reading. **Use forecast** switches only the wind to the 10 m estimate. **Use station** restores the beach measurement. Shared links preserve the choice and load the latest available data.

The station measures wind at about 5 m. It can report calm while the 10 m forecast shows wind. The simulator accepts zero speed. A missing or expired observation falls back to forecast wind. The cutoff is 15 minutes from observation, including collection and delivery delays. **Refresh** checks for a newer snapshot. It cannot force the station to take a reading. Future hours and all marine forecasts use Open-Meteo.

Set incoming sargassum yourself. Adjust the current or water level to use a local measurement across forecast hours. **Restore forecast current and level** clears both overrides. Editing wind switches to Automatic. Choosing a fixed wave height switches to Manual.

**Cached** means a refresh failed and the last forecast is less than an hour old. **No feed** means the selected hour is missing, expired or outside the supported range. The viewer then uses reference conditions and any manual overrides. Open the weather panel for details and **Refresh** to try again. Compare loads only after checking the source and warnings. The forecasts cannot establish when to remove the barrier.

### Wave breaking and component warnings

In the [bay with the extension](../reports/three.html?case=route-case1&view=bay&ext=-25), click **kW/m** between the current and wind controls. Power is the main-line average. Its colour and frequency label describe the most exposed point on either active section. Yellow means occasional breaking (at least one wave in 1,000), orange means frequent breaking (at least one in 100). The overlay follows the net in Bay and Full reach. Use the checkbox in the list to hide it.

Each row gives the range along the net and the estimated frequency, depth, wave height, power and nearest moorings at its most exposed point. Measure along the main from the south end and along the extension from its hinge. Pick a row to zoom in. A single wave can break across several locations, so avoid adding the hourly counts.

Red dots and the **Load ≥ ref** button identify scenario peaks at or above a configured comparison load. Open the list to see the component, peak and reference in kN. The side panel and trace show the separate replay. Set comparisons under **Layers → Colour by load**. Rope and bridle comparisons start unset. These estimates use assumed moorings and exclude impact loads from breaking waves. They cannot predict a failure or tell you when to remove the barrier.

## What the two renders share

[The Blender waterline model](../models/waterline.blend) supplies the post shafts, bindings, caps, two post floats and seams, the curved screen, lacing, edge lines, two-ring mooring body, eyes, pins and illustrative sargassum. `just export-three` exports its rest mesh, material parameters, UVs, skin weights and 101 joints with Blender's glTF exporter. The resulting GLB is in `build/three/waterline.glb`. A compressed copy in [a local script](../reports/assets/waterline.glb.js) allows the browser to load it even from a file URL.

The browser places the joints and the shared buoy eyes from each saved frame. Both renders use the recorded ends of the two bridles and the rope and chain nodes. Axes in the simulation are metres along the reach, shoreward and up. Three.js uses (along, up, −shoreward). Frame zero in the viewer is frame one in Blender. A camera link stores its position and target in Three.js coordinates with vertical field of view 38° and the captured aspect ratio.

The browser draws the net weave, surface, lights, selected-line colours, chain links and bed fittings in real time. The water follows the saved wave phases. Fine ripples, refraction, light patterns and floating plants are visual details. The seaweed layout does not quantify blockage. The loads use the run's uniform depth. The drawn bed follows the survey outside a levelled pad around the reach. Both renders use straight segments for slack bridle branches, so the line shapes do not predict slack loops or chafe. Installed line lengths and eye heights still need measurements.

## Save an image

The camera button offers a PNG. A standalone copy captures the Three.js frame. With the optional renderer connected, **Blender still** also creates a Cycles image. Toggle **Show 3D preview** to compare the same viewpoint. The still omits interface labels, force colours, illustrative bed sockets and the bay scenery.

From the development shell, use a link produced by **Share view**. The last three arguments are optional and set output, width in pixels and samples.

```sh
just render-view 'PASTE_SHARE_LINK_HERE' build/inspection.png 1600 36
```

The command parses the link locally. It reads the corresponding record in `reports/assets/cases` and never downloads the link. Case 1, the SWAN D waterline film and the free-heave example use their own animated scenes. Other frames are posed on the waterline model with the saved post, line and eye positions. Cycles rebuilds a single wave surface across the reach and uses Blender's glass and sky shaders. Its lighting and reflections can differ from the browser preview.

## Optional Tailscale renderer

A static copy already includes the full interactive viewer. To add GPU or CPU stills, serve a separate copy of the site on a private Tailscale host. Keep private inputs, machine configuration and the checkout's Git metadata outside that copy.

On the same host, save a local TOML file under `build/`. Set `origin` to the exact HTTP origin of the site using the host's Tailscale IPv4 address and static server port. Set `port` to a fresh, unused high port for the renderer. The following shell example assumes the static site's port is in `SITE_PORT`.

```sh
mkdir -p build
cat > build/cycles.toml <<EOF
origin = "http://$(tailscale ip -4):${SITE_PORT}"
port = $(python -c 'import secrets; print(49152 + secrets.randbelow(16384))')
threads = 4
samples = 16
size = 1280
cuda = false
EOF
just render-service build/cycles.toml
```

In a second shell, run `just link-renderer build/cycles.toml build/site` after copying the latest static files into `build/site`. This writes the renderer port only to the deployed viewer. Run it again after refreshing that copy. The page and the service must be reachable from the viewing device. CUDA is optional and requires a working local Cycles CUDA installation.

Restrict access to trusted tailnet devices. Any device allowed to call the service can consume render time. The endpoint checks the destination address, client range, HTTP host and origin. It accepts only a small set of typed camera and visibility options for local cases. It has no file picker, arbitrary URL fetch, client-controlled output path or arbitrary command. It runs one job at a time, bounds the image size and keeps the last six successful results in memory. Keep it off the public internet.

## Regeneration and checks

- `just waterline` rebuilds the source scene and refreshes its GLB. `just export-three` alone re-exports an edited scene.
- On Linux, `nix run .#check-viewer` opens the packaged page in headless Chromium. It checks that mouse and touch panning move the camera and target together, that links preserve the camera and layers, that the bay view reports a depth and levels the bed, and that every anchor remains selectable on phone and desktop layouts.
- `just three` resamples the site scenery into `reports/assets/site.js` and packages the saved replays. `just verify-three` checks the Blender source hash and uses Three.js to evaluate actual skinned vertices, pin centres and line segments across three animations.
- `just vendor-three` rebuilds the pinned, locally served Three.js, glTF loader, environment and orbit controls. The [MIT license](../reports/assets/three.LICENSE.txt) travels with the bundle.
- `just verify-blender` and `just verify-movies` check scene and film outputs separately.
