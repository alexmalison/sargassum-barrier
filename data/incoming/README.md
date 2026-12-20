# Field data

Place original files here to keep them out of git. Work on copies. Keep the originals, survey dates and any quality flags.

- For a survey, send XYZ/CSV soundings, GeoTIFF, BAG, LAS/LAZ or the original chart. Identify longitude/latitude or projected CRS and zone, metres or feet, sign, water-level corrections, vertical datum and survey date. Include tide or vessel offsets when relevant.
- For moorings, include anchor ID, bottom position and depth, corresponding surface ID, barrier station, end restraints, installed rope and chain lengths, material and load–extension curve, pretension or slack and photos. Record which positions are unused or proposed.
- For forcing, include local wave spectra or height/period/direction, water level, current vector with sensor depth, wind with sensor height and synchronized tension records. Give the time zone, north reference and direction convention.

Do not overwrite the original KML or historical register. A newer survey should be compared with the existing references before changing the seabed.

## Compare a bathymetric survey

Run from the repository root. Keep the source in this ignored folder. A comparison writes a fresh local `build/compare/<name>-<run>/` directory and prints its path. It leaves the baseline, map and model unchanged.

Try the archived echo soundings first.

```sh
direnv exec . python -m barrier.compare data/site/echo-soundings-2013.csv \
  --crs EPSG:4326 --units m --positive up --datum "regional mean sea level"
```

For a raster check, compare the [ArrecifeSAM baseline](../README.md#depth-and-imagery) with itself. Its 121,288 valid cells should have zero discrepancy.

```sh
direnv exec . python -m barrier.compare data/site/arrecifesam-v4.tif \
  --units m --positive up --datum "unspecified (ArrecifeSAM v4)"
```

Replace the file and conventions with those in the survey metadata.

- CSV needs a header. The default columns are `X,Y,Z`. Use `--columns lon lat depth` for other names. XYZ uses three headerless fields separated by whitespace or commas, with optional `#` comments.
- Supply `--crs` for point files and rasters without an embedded horizontal CRS. X comes first, longitude then latitude in degrees or easting then northing in the CRS units. WGS 84 / UTM zone 16N is `EPSG:32616`.
- Single-band GeoTIFFs use pixel centres and the file's mask, scale and offset. Use `--nodata -9999` to exclude an extra raw Z value before scaling. Blank CSV heights and nonfinite heights are skipped.
- For Z, choose `--units m`, `ft` (international feet) or `us-ft` (US survey feet). Choose `--positive up` for negative bed heights or `--positive down` for positive depths. Samples at or above the stated reference are excluded and counted. Give the vertical reference with `--datum` and keep the survey date and correction history alongside the source.

`cells.csv` gives UTM cell centres, sample counts and depths in metres, positive down. Each row averages the survey samples in one native 4 m cell. A positive difference means the survey is deeper than the satellite estimate. A blank means the satellite has no value there.

`summary.json` counts excluded samples and overlap. Each paired cell has equal weight in the signed mean, median, mean absolute error and root mean square error. There is no interpolation or vertical datum conversion. The baseline's vertical reference is unspecified. Differences can include datum offsets, water levels, source errors, differences in resolution and changes over time.
