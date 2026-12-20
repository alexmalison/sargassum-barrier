# Half Moon Bay field register

[Download the blank CSV](field-verification.csv) or create a private working copy from the project root. The incoming directory is ignored by Git. Generation refuses to replace a changed file. Use a new filename if you already have field entries.

```sh
direnv exec . python -m barrier.register --output data/incoming/field-verification.csv
direnv exec . python -m barrier.register --check data/incoming/field-verification.csv
```

Import the UTF-8 CSV with labels, IDs and dates set to **text**. Keep all 68 rows and edit only `field_*` columns. Sorting whole rows is fine. Each `mark_key` combines the April 2026 snapshot, layer and exact label. Keep `86.0` and `86F` separate. Leave unknowns blank.

## Reading the map

The [KML](../site/hmb-anchors-april-2026.kml) records surface GPS marks. Some entries date back to 2023. Label patterns suggest 58 candidates, eight E stations and two other marks. **No candidate is a confirmed anchor.** The [satellite depth](../README.md) at the surface position has an unspecified vertical datum.

Chainage starts at the south end of each drawn line. Offset is the shortest horizontal distance to the line in the mark’s own layer, in UTM 16N. The [map](../../reports/site.html) can highlight candidate offsets strictly greater than each comparison distance. Join the [comparison CSV](../derived/offset-check.csv) by `mark_key` to inspect all 58 candidates. The three decimal places preserve the calculation and do not specify GPS accuracy.

| Map choice | Horizontal comparison | Candidates over |
| --- | --- | --- |
| Original | 25 m rope + 10 m chain to the buoy eye, excluding the bridle | 31 of 58 over 35 m |
| Written + eye | Written lengths + 1.17 m neutral horizontal bridle reach | 26 of 58 over 36.17 m |
| Sketch + eye | 30 m rope + 10 m chain + 1.17 m neutral horizontal bridle reach | 14 of 58 over 41.17 m |

The register preserves the original `reported_leg_m` and `candidate_over_length` columns. A blank flag means the mark has another role. The [written account](../barrier-inputs.json) takes precedence. The sketch gives a different rope length to check in the field.

Each comparison assumes the surface fix is directly above the bottom point and the post stands at the nearest point on the drawn route. For the [assumed bridle](../illustrative-reach.json), two equal 1.25 m branches connect the two ends of a 1.50 m post to two buoy eyes 0.62 m apart. Each spans 0.44 m vertically and 1.17 m horizontally. Count the shared horizontal reach once. The two bridle cases give upper bounds at zero depth difference between eye and bottom point, with rope and chain straight and the eye toward the mark. The comparisons ignore movement, stretch and slack. Neither a high nor a low offset establishes an installed connection or diagnoses a fault.

## Field entries

- Use YYYY-MM-DD for the observation date. Record what was seen and its status. Cite a photo, dive log or survey in `field_evidence_ref` for any assigned ID. If several lines share a post, identify each buoy and its connections separately in a schedule keyed by `mark_key`.
- Enter paired WGS 84 longitude and latitude in decimal degrees for each bottom or attachment fix. Record method and uncertainty. Measure depth positive down in metres and identify the water level or datum. For attachment chainage give the actual alignment, origin and direction.
- Record measured rope and chain lengths separately from the short bridle legs. Use `field_rigging` for material, connectors, measurement endpoints, load state, end restraints and slack or pretension. Use `field_notes` for uncertainties.

The [cross-section](../../reports/cutaway.png) distinguishes the post floats from each separate buoy. Record observations in the optional columns below. Use nonnegative numbers without unit suffixes. Enter zero only if measured or confirmed absent. Keep the reference assumptions out of observation fields.

| Optional column | What to record |
| --- | --- |
| `field_bridle_upper_m` | Length along the upper branch from the net post top to the upper buoy eye, in metres |
| `field_bridle_lower_m` | Length along the lower branch from the post foot to the lower buoy eye, in metres |
| `field_eye_to_stack_midpoint_m` | Distance from the lower eye centre to the midpoint of the float stack along its stem, in metres |
| `field_upper_eye_to_stack_midpoint_m` | Distance from the upper eye centre to the float stack midpoint, in metres |
| `field_buoy_displacement_L` | Combined displacement of the rings on that one buoy, in litres. Record immersion or the rated condition in the notes |
| `field_post_flotation_L_per_m` | Displacement of the net-post floats per metre of barrier, excluding separate mooring buoys. Document post spacing, immersion and measurement basis |
| `field_rigging_evidence_ref` | Photo, test record, measurement sheet or supplier reference supporting the measurements. If one source covers the row, `field_evidence_ref` suffices |

The check accepts partial observations and older copies without these columns. It detects missing or changed references and common entry errors. It cannot verify the physical installation. To add fields to an older copy, append the new headers and keep the original columns unchanged. Run `direnv exec . python -m barrier.register` to check the blank template against its generator and `direnv exec . just map` to reproduce the map and comparison table from public inputs.
