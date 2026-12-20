# Half Moon Bay sargassum barrier

A survey, a wave model and a time-domain mooring experiment for Bahía de la Media Luna, Akumal, Mexico. **Use this model to compare assumptions and plan measurements.** The installed connections and local forcing are still unknown. The model cannot certify an anchor or establish a safe operating limit.

[![An illustrated section of the net, floats and central mooring in a simulated directional sea](reports/irregular.png)](reports/irregular.png)

## Explore the results

[Download the project ZIP](https://github.com/colonelpanic8/sargassum-barrier/archive/refs/heads/main.zip) and unzip it. Open the HTML files in a browser. They work offline with no Python, Nix or web server. Keep each MP4 beside its matching HTML file. GitHub's file viewer shows HTML source.

| Open | What to try |
| --- | --- |
| [Irregular-wave film](reports/irregular.html) · [MP4](reports/irregular.mp4) | Jump to the strongest recorded pull in the first three minutes of SWAN D, seed 17. The 20 s excerpt is centred on this event. |
| [3D replay](reports/replay.html) | Orbit below the water, switch between five regular cases and the irregular example, and inspect individual lines. |
| [Waterline film](reports/waterline.html) · [MP4](reports/waterline.mp4) | Scrub ten seconds of regular waves with the centre line's top tension and anchor components. |
| [Bathymetry and GPS](reports/site.html) | Compare the April 2026 surface marks, alignment profiles, echo soundings and satellite data. |
| [Waves across the bay](reports/waves.html) | Switch between four assumed sea states and inspect the effect of bed friction every 4 m. |
| [Weather records](reports/weather.html) | Compare the June 2024 calm and storm intervals. Check the distance and timing of each source. |

### Blender

The project includes editable, self-contained Blender 5.3.1 files. Select the scene in the top bar. Use the camera view and F12 to render a frame, or Space to play a baked animation.

- [Half Moon Bay](models/half-moon-bay.blend) contains the true-scale metric survey, [overview](reports/overview.png) with 8× vertical relief, [section detail](reports/detail.png) and [animated 100 m reach](reports/reach.png). In the metric scene, switch on optional collections in the Outliner to inspect the different survey epochs.
- [Irregular waves](models/irregular.blend) shows a 20 s excerpt of the SWAN D simulation. Frame 241 is the peak in the first three minutes of seed 17.
- [Regular waves](models/waterline.blend) shows two cycles of a single 2 m, 5 s wave. The moving screen and moorings follow the solver output. The small ripples and floating sargassum are illustrative.

## Try your own weather

Copy [weather-cases.csv](data/examples/weather-cases.csv) into `data/incoming/` and edit the wave height and period, signed wind and current, and blocked fraction. Run `just scenarios data/incoming/my-weather.csv 60` in the development shell for a minute per case. Open the generated `replay.html` to compare rows or use `just custom-waterline` with a case JSON to make a new Blender animation. The [worked example](data/examples/README.md) explains each input and where to find the outputs. Use **local regular wave height** for this experiment. The SWAN runs use a separate spectral input.

## What the model represents

The [reported layout](data/barrier-inputs.json) describes 750 m of Okean-Net 18/150 with 30 offshore and 10 inshore moorings. The [April map](https://www.google.com/maps/d/viewer?mid=1zK8bD0z9gLEyqiBr8nbf0XvWex69kWg) contains a 671.66 m main line and a separate 197.58 m extension. Of 58 possible anchor marks, **31 are more than 35 m horizontally from the relevant line**. That already exceeds the reported rope plus chain length before allowing for depth. The survey preserves every surface mark. The simulated legs have separate, hypothetical IDs.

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
| `just build` | Refresh survey tables, map, weather, five regular cases and replay. Reuses archived irregular data. |
| `just simulate case1` | Recalculate just the baseline regular case. |
| `just validate 3` | Run the numerical sensitivity study with three worker processes. |
| `just transect`, `just irregular 3`, `just waves` | Refresh the 1-D SWAN runs, 12 three-minute mooring simulations and wave viewer, in that order. |
| `just blender`, `just waterline`, `just irregular-blender` | Rebuild the respective Blender files from the saved outputs. |
| `just verify-blender` | Reopen and check the packed scenes, animation frames and water surface. |
| `just movie`, `just movie-irregular` | Render the regular or directional sequence and encode H.264. Rendering can take considerable time and disk space. |
| `just verify-movies` | Decode the two films and compare frame counts and timing with the numerical records. |
| `just register` | Make a private copy of the 68-row field register. |
| `just laboratory` | Reproduce the [drag and stiffness comparisons](data/laboratory/README.md) from the experimental data and catalogues. |
| `just references` | Download original diagrams, reports, supplier sheets and photographs from their public sources. |
| `just check` | Run formatting, lint, type, source checksum, solver smoke and offline test checks. |

The worker count defaults to one. Use `just --list` for all recipes. Rebuild dependent scenes and movies after changing their input cases. Keep new survey originals in `data/incoming/`, which is ignored by Git.

## Sources and reuse

See the [data catalogue](data/README.md), [project reference archive](references/README.md) and [source metadata](data/sources/README.md) for dates, locations, attribution and reuse terms. The [MIT license](LICENSE) covers original software. Third-party source material retains its own terms.
