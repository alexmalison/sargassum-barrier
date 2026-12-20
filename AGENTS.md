# Half Moon Bay

Run commands from the checkout root with `direnv exec . just ...`. The pinned development shell includes the modelling tools. The CI shell omits the desktop applications. Use `just --list` for recipes.

- Keep source evidence in `data/site`, `data/regional`, `data/history` and `data/metocean`. Preserve originals and attribution, and update `data/sources/checksums.sha256` deliberately when replacing a snapshot. Keep new field originals in the ignored `data/incoming` directory. Fetch the public reference documents with `just references`.
- KML and GeoJSON coordinates are longitude then latitude. Calculations use UTM 16N, EPSG:32616. Depth is positive down and elevation is positive up. Preserve absent cells and distinguish reference surfaces. Surface fixes, historic anchors, hypothetical legs and confirmed rigging are different records.
- Edit the generators under `src/barrier` and `scripts`. Keep templates, reports and committed derived data in sync. `just build` regenerates the survey, weather and simulation reports. `just validate` independently reruns the sensitivity study. The numerical solver owns motion. Blender and the interactive replay consume its saved samples.
- Use `just fmt-check`, `just lint` and `just test tests/test_<area>.py` for focused changes. `just check` runs the offline CI checks. Rebuild changed scenes with `just blender` or `just waterline` and run `just verify-blender`. Use `just movie` to regenerate the film. Never resume a render after changing a scene.
- Keep illustrative loads separate from observations, design limits and failure predictions. Record the scope of changes to assumptions, units and boundary conditions in the model notes.
