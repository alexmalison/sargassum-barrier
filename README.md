# Half Moon Bay sargassum barrier

A survey, a wave model and a time-domain mooring experiment for Bahía de la Media Luna, Akumal, Mexico. **Use this model to compare assumptions and plan measurements.** The installed dimensions and local forcing still need verification. The model cannot certify an anchor or establish a safe operating limit.

[![An illustrated section of the net, floats and central mooring in a simulated directional sea](reports/irregular.png)](reports/irregular.png)

## Explore the results

[Download the project ZIP](https://github.com/colonelpanic8/sargassum-barrier/archive/refs/heads/main.zip) and unzip it. Open [index.html](index.html) for the full project or go straight to [Limiting scenarios](reports/limits.html). They work offline with no Python, Nix or web server. Keep each MP4 beside its matching HTML file. GitHub's file viewer shows HTML source.

| Open | What to try |
| --- | --- |
| [Three.js model](reports/three.html) | Orbit the Blender rig, strip away layers, isolate a mooring, plot its force and save a still. |
| [Live barrier simulation](reports/three.html?waves=live&view=bay) | Compare HMB Fortuna wind with Open-Meteo and explore the 72-hour forecast. Requires internet. |
| [Wind, waves and extension angles](reports/angle-study/weather.html) | Weather-weighted transport at 80 angles, storm-hour comparisons and component peaks on assumed moorings. |
| [200 m extension scenarios](reports/angle-study/extension.html) | Compare beach deposits and component loads across extension angles, explore different currents and download the scenario tables. |
| [Limiting scenarios](reports/limits.html) | Change the component and comparison load, inspect each weather path and open 13 paired 3D replays. Copy a point link to share the selected conditions. |
| [Bay, rigging and forces](reports/barrier.html) · [MP4](reports/barrier.mp4) | Watch the 36 s film from the mapped route to the bridle, moving net, anchor forces and half-hour context. |
| [Inspect the rigging](reports/rigging.html) | Play a close-up of both buoy attachments and zoom in on the post seams, waterline and underwater views. |
| [Freeboard](reports/freeboard.html) | See when the top of the net goes underwater and compare 25 m and 30 m mooring ropes. |
| [Load histories](reports/loads.html) | Compare 3 minutes with 30 minutes for all 12 directional simulations at 24 and 240 Hz. |
| [Irregular-wave film](reports/irregular.html) · [MP4](reports/irregular.mp4) | Jump to the strongest recorded pull in the first three minutes of SWAN D, seed 17. The 20 s excerpt is centred on this event. |
| [3D replay](reports/replay.html) | Orbit below the water, inspect each line and switch among five regular cases, free heave, the film excerpt and twelve full-record peak clips. |
| [Waterline film](reports/waterline.html) · [MP4](reports/waterline.mp4) | Scrub ten seconds of regular waves with the centre line's top tension and anchor components. |
| [Bathymetry and GPS](reports/site.html) | Compare the April 2026 surface marks, alignment profiles, echo soundings and satellite data. |
| [Waves across the bay](reports/waves.html) | Switch between four assumed sea states and inspect the effect of bed friction every 4 m. |
| [Weather records](reports/weather.html) | Compare the June 2024 calm and storm intervals. Check the distance and timing of each source. |

### What the simulations found

Among ten weather paths, seven reach an assumed **58.84 kN** anchor load below the estimated wave-breaking height. An eighth crosses above the estimate and is flagged. None reaches the 156.91 kN catalogue breaking strength of the two longitudinal ropes together. The [load search](docs/limits.md) includes 82 weather settings, 32 extra numerical checks and 100 comparisons at other loads. None of the component capacities is field verified.

In the [vertical-motion study](docs/freeboard.md), the first loss of freeboard under 2 m, 5 s waves falls between 1.28125 and 1.3125 m/s of shoreward current with the written 25 m rope. With the sketch's 30 m rope it moves to 1.4375–1.46875 m/s. Each leg also has 10 m of chain. Assumed flotation can change which cases submerge. In the [directional simulations](data/derived/longrun/README.md) all three Sea C runs and one Sea B run reach the anchor comparison in 30 minutes. These synthetic runs provide no failure probability.

### Interactive model

Start at the [waterline](reports/three.html?case=case1&view=surface&frame=89). Use **Layers** to hide the water, net, posts, floats, individual bridle branches, buoy bodies or metal fittings. Try [O3 with its buoy body removed](reports/three.html?case=case1&view=rig&leg=O3&frame=89&solo=1&water=2&hide=buoys). **Show all** restores the assembly. Hiding a part changes only its visibility. The simulation still includes it.

Open [the connections at O3](reports/three.html?case=case1&leg=O3&view=rig&frame=89) to inspect both buoy eyes. Choose [**Pan**](reports/three.html?case=case1&leg=O3&view=surface&frame=89&drag=pan) to move the view with one finger or a left drag. **Orbit** rotates the camera. Pinch or scroll to zoom. **Recenter** restores the current view preset. Use **Full reach** to jump to another mooring. Choose **Anchor**, **Rope**, **Upper tie** or **Lower tie** to change the trace, then **Peak pull** to see the highest 24 Hz sample in the clip. **Share view** keeps the case, frame, camera, drag mode, mooring, force, water mode and visible layers. File links work on the computer holding that copy. A served link works for anyone who can reach that server.

The viewer needs WebGL 2 and the accompanying `reports/assets` directory. It loads one run at a time. Only Live weather needs an internet connection. The [Canvas replay](reports/replay.html) also works without WebGL. In a crossing case the **event** button points to the 3D frame nearest the extreme recorded at 240 Hz. That instant can fall between two animation frames. The water surface uses the saved phases. Fine ripples, the seabed texture and hardware details are illustrative. Slack bridle segments are drawn straight between their simulated endpoints.

**Save still** downloads a WebGL image. When the private renderer is connected, **Blender still** sends the camera and layer selection to Cycles. You can compare the two images and save either PNG. A checkout also supports `just render-view 'PASTE_SHARE_LINK_HERE'`. See [Blender geometry and stills](docs/interactive.md) for the export path, the optional private service and limits of the visualisation.

### Blender

The project includes editable, self-contained Blender 5.3.1 files. Select the scene in the top bar. Use the camera view and F12 to render a frame, or Space to play a baked animation.

- [Half Moon Bay](models/half-moon-bay.blend) contains the true-scale metric survey, [overview](reports/overview.png) with 8× vertical relief, [section detail](reports/detail.png) and [animated 100 m reach](reports/reach.png). In the metric scene, switch on optional collections in the Outliner to inspect the different survey epochs.
- [Irregular waves](models/irregular.blend) shows a 20 s excerpt of the SWAN D simulation. Frame 241 is the peak in the first three minutes of seed 17.
- [Free heave](models/free-heave.blend) compares the moving top edge and local water level at station 13 m. [See the measurement](reports/free-heave.png).
- [Regular waves](models/waterline.blend) shows two cycles of a single 2 m, 5 s wave. The moving screen and moorings follow the solver output. The small ripples and floating sargassum are illustrative.

## Try your own weather

Copy [weather-cases.csv](data/examples/weather-cases.csv) into `data/incoming/` and edit the wave height and period, signed wind and current, and blocked fraction. Run `just scenarios data/incoming/my-weather.csv 60` in the development shell for a minute per case. Open the generated `replay.html` to compare rows or use `just custom-waterline` with a case JSON to make a new Blender animation. The [worked example](data/examples/README.md) explains each input and where to find the outputs. Use **local regular wave height** for this experiment. The SWAN runs use a separate spectral input.

## What the model represents

The [reported layout](data/barrier-inputs.json) describes 750 m of Okean-Net 18/150 with 30 offshore and 10 inshore moorings. The [April map](https://www.google.com/maps/d/viewer?mid=1zK8bD0z9gLEyqiBr8nbf0XvWex69kWg) contains a 671.66 m main line and a separate 197.58 m extension. Of 58 possible anchor marks, **31 are more than 35 m horizontally from the relevant line**. That already exceeds the reported rope plus chain length before allowing for depth. The survey preserves every surface mark. The simulated legs have separate, hypothetical IDs.

The net runs the full height of each post. Each [mooring buoy](reports/cutaway.png) has one fitting below its floats. The upper bridle runs from the top of the post and the lower bridle from its foot to that fitting, which also holds the rope to the anchor chain. The owner specified this shared attachment and 2 m branches. The model puts the fitting 0.40 m below the centre of the float stack. The opposing moorings at the centre have distinct buoys.

For the 100 m pilot, Python computes the flexible screen response and exchanges motion and forces with MoorDyn. SWAN supplies a local directional spectrum for the irregular runs. Blender and the browser read the saved positions, forces and wave phases. The [model notes](docs/model.md) explain the equations, numerical checks and limitations.

The most useful next measurement is a verified match between seabed anchors, installed line lengths and their actual connection points. Pair it with local water level, waves, current and synchronized tension on neighbouring lines. The [field register](data/templates/README.md) and [survey import instructions](data/incoming/README.md) are ready for a newer survey.

## Reproduce the work

With Nix flakes and direnv enabled, run the following from a terminal. The first load fetches the pinned development environment.

```sh
git clone git@github.com:colonelpanic8/sargassum-barrier.git
cd sargassum-barrier
direnv allow
direnv exec . just doctor
direnv exec . just overview
```

Alternatively run `nix develop` from a checkout. The full shell includes Python and GIS tools, SWAN, MoorDyn, MoorPy, Blender, QGIS, FFmpeg and JupyterLab. FreeCAD and FEMNET are included on Linux. The macOS Blender package targets Apple Silicon. The smaller `nix develop .#ci --command just check` runs the offline tests without desktop applications.

| Command in the development shell | Result |
| --- | --- |
| `just build` | Refresh the tables, map, weather, regular cases and offline viewers from the available data. |
| `just limits 3`, `just freeboard 3`, `just crossings 3` | Recompute the load and clearance searches, then reproduce both sides of each crossing at 240 Hz. |
| `just longrun 3`, `just peaks 3` | Compute all twelve 30-minute realizations, then verify and extract the 20 s peak clips. |
| `just open-three`, `just export-three` | Open the offline model or refresh its meshes from the saved waterline scene. |
| `nix run .#check-viewer` | Test the 3D controls, camera sharing, layers and anchor buttons in headless Chromium on Linux. |
| `just three`, `just verify-three` | Package each case and check all net seams, pins and rope segments in three representative animations. The pinned [Three.js library](reports/assets/three.LICENSE.txt) is included. `just vendor-three` rebuilds it from the verified upstream archive. |
| `just screening`, `just clearance`, `just loads`, `just replay` | Rebuild the viewers from existing numerical archives without rerunning the simulations. |
| `just simulate case1` | Recalculate just the baseline regular case. |
| `just validate 3` | Run the numerical sensitivity study with three worker processes. |
| `just transect`, `just irregular 3`, `just waves` | Refresh the 1-D SWAN runs, 12 three-minute mooring simulations and wave viewer, in that order. |
| `just blender`, `just waterline`, `just irregular-blender`, `just heave-blender` | Rebuild the respective Blender files from the saved outputs. |
| `just verify-blender` | Reopen and check the packed scenes, animation frames and water surface. |
| `just movie`, `just movie-irregular` | Render the regular or directional sequence and encode H.264. Rendering can take considerable time and disk space. |
| `just movie-cutaway` | Render a water-free [5 s close-up](reports/rigging.html#motion) of the Case 1 centre post and both buoys. |
| `just combined` | Assemble the bay, bridle, load traces and irregular film. Run after `just movie-irregular`. |
| `just verify-movies` | Decode the four films and compare frame counts and timing with the numerical records. |
| `just register` | Make a private copy of the 68-row field register. |
| `just laboratory` | Reproduce the [drag and stiffness comparisons](data/laboratory/README.md) from the experimental data and catalogues. |
| `just references` | Download original diagrams, reports, supplier sheets and photographs from their public sources. |
| `just check` | Run formatting, lint, type, source checksum, solver smoke and offline test checks. |

The worker count defaults to one. Use `just --list` for all recipes. Rebuild dependent scenes and movies after changing their input cases. Keep new survey originals in `data/incoming/`, which is ignored by Git.

## Sources and reuse

See the [data catalogue](data/README.md), [project reference archive](references/README.md) and [source metadata](data/sources/README.md) for dates, locations, attribution and reuse terms. The [MIT license](LICENSE) covers original software. Third-party source material retains its own terms.
