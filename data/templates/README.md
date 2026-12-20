# Half Moon Bay field register

[Download the blank CSV](field-verification.csv) or create a working copy in the ignored incoming directory. Run these commands from the project root.

```sh
direnv exec . python -m barrier.register --output data/incoming/field-verification.csv
direnv exec . python -m barrier.register --check data/incoming/field-verification.csv
```

Import the UTF-8 CSV with labels, IDs and dates set to **text**. Keep all 68 rows and edit only `field_*` columns. Sorting whole rows is fine. Each `mark_key` combines the April 2026 snapshot, layer and exact label. Keep `86.0` and `86F` separate. A blank means unknown.

## Map references

The [KML](../site/hmb-anchors-april-2026.kml) supplies surface GPS marks. Some date back to 2023. The role is a guess from the label. Numbers with an optional `.0`, `B` or `F` suffix are candidates. An `E` followed by digits suggests a station. Other labels are unclassified.

Chainage runs from the south end of each drawn line to the nearest point on that line. Offset is the shortest horizontal distance to the line in UTM 16N. The 31 candidates marked `yes` exceed the [reported](../barrier-inputs.json) 25 m rope plus 10 m chain. The flag is blank for other roles. This comparison cannot identify connections. [Satellite depth](../README.md) estimates depth below the surface mark. Its vertical datum is unspecified.

## Field entries

- Use YYYY-MM-DD for the observation date. Record what was seen, its status and a photo, dive log or survey reference. Assign IDs only with supporting evidence. For shared or multiple connections, link a separate schedule by `mark_key`.
- Enter each bottom or attachment fix as paired WGS 84 longitude and latitude in decimal degrees. Record method and uncertainty. Measure depth positive down in metres and identify the water level or datum. For attachment chainage give the actual alignment, origin and direction.
- Record measured rope and chain lengths separately. Use `field_rigging` for material, connectors, end restraints and slack or pretension. Use the notes for uncertainties.

The check accepts partial observations. It detects missing or changed references and common entry errors. It cannot verify the physical installation. Run `direnv exec . python -m barrier.register` to reproduce the template. Generation refuses to replace a changed file.
