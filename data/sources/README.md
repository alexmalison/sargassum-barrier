# Source snapshots

The input files are regional extracts, small enough to use offline. Keep the original pixel centres, NoData flags, units and vertical references when creating a new comparison. The [catalogue](../README.md) contains attribution and limitations.

| Snapshot | Acquisition and processing |
|---|---|
| [CONABIO v4 release](figshare_17868773_metadata.json) | [Satellite_bathymetry.zip](https://ndownloader.figshare.com/files/32630009), SHA-256 `d9005e1acd143421e8cef55567552999628669c8a9be07eb5fc25df4b68fe3f6`. Read native window `(14229, 33182, 705, 638)` in column, row, width, height order. Output bounds (466918, 2255108, 469738, 2257660) in EPSG:32616. A [metadata PDF](../../references/arrecifesam-v4-metadata.pdf) accompanies the national raster. |
| [CONABIO in-situ release](figshare_16727683_metadata.json) | [InSitu_Bathymetry.zip](https://ndownloader.figshare.com/files/34170798). Project Akumal–Tulum 2013 observations into UTM 16N to select the window described in the catalogue. Preserve the original geographic coordinates. See the [campaign metadata](../../references/echo-soundings-metadata.pdf). |
| [ATL24 passes](atl24-passes.json) | Pass dates, product version, granules and query provenance. Only seafloor-class returns are in the CSV. The signed surface-relative height is negative under water. No merging across vertical datums. |
| [Sentinel STAC item](sentinel-2-stac.json) | Read the [true-colour asset](https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/16/Q/DH/2026/11/S2C_16QDH_20261121_0_L2A/TCI.tif) at 10 m in EPSG:32616, window bounds (466920, 2255110, 469740, 2257660). |
| NOAA ETOPO | Native 15 arcsecond [N30W090 surface tile](https://www.ngdc.noaa.gov/mgg/global/relief/ETOPO2022/data/15s/15s_surface_elev_gtif/ETOPO_2022_v1_15s_N30W090_surface.tif) cropped to (−87.6, 20.1, −86.3, 20.8), EPSG:9518. |
| [OpenStreetMap features](../site/shoreline-osm.geojson) | © OpenStreetMap contributors, [ODbL 1.0](https://www.openstreetmap.org/copyright). Derived from the [Overpass API](https://overpass-api.de/), database timestamp 2026-12-20 00:00:21 UTC. Only contiguous runs of known nodes for local coastline, beach and water features are retained. This layer is separate from the bathymetry. |

[DataCite records](datacite.json) retain the DOI, publication year, title and rights entries for the satellite bathymetry, the echo soundings and the [patch drag workbook](../laboratory/README.md). The DOI-specific records can be retrieved from `https://api.datacite.org/dois/<DOI>`.

Release metadata is limited to public fields. The source [checksums](checksums.sha256) cover the site, regional, metocean and historical extracts, acquisition metadata, metadata PDFs, the archived boom study, laboratory references and source index. Run `just verify-data` from the project root. The linked project documents have a [separate download manifest](../../references/manifest.json).
