# Historical layouts and installation records

Everything here describes proposed or past configurations of the Half Moon Bay barrier. None of it describes the present rigging. April 2026 surface GPS markers live in [data/site](../site). Source documents are listed in [references/manifest.json](../../references/manifest.json) and the `source_ids` and `sources` fields below refer to ids in that manifest.

Coordinates are WGS 84. GeoJSON uses longitude then latitude. Lengths are WGS 84 geodesic metres.

| File | Stage | Content |
|---|---|---|
| [anchors-proposal-2022.csv](anchors-proposal-2022.csv), [anchors-proposal-2022.geojson](anchors-proposal-2022.geojson) | Proposed, never built as drawn | 53 positions (including ST and LAND 1) of the curved 1,000 m concept from the May 2022 protocol and CONANP oficio DRBCM/159/2022. UTM 16Q values as printed, with converted latitude and longitude. |
| [anchors-2023-07.csv](anchors-2023-07.csv), [anchors-2023-07.geojson](anchors-2023-07.geojson) | Installed July 2023 | 45 anchors printed in the 8 August 2023 activity report for the 700 m layout. Role labels are an interpretation of layout and numbering. |
| [anchor-map-2023-layers.geojson](anchor-map-2023-layers.geojson), [anchor-map-2023-points.csv](anchor-map-2023-points.csv) | Mixed 2023 revisions | Every layer of the earlier public map *HMB Anchor Coordinates*, 228 features. The CSV lists the 220 single points. |
| [installation-activity.csv](installation-activity.csv) | November 2022 to November 2024 | 138 dated field activities from the published daily log, in the original Spanish. |
| [timeline.csv](timeline.csv) | 2020 to 2024 | Dated project events with their source. |
| [project-facts.json](project-facts.json) | All stages | Barrier lengths, anchor counts, proposed anchoring hardware, catalogue specifications and line geometry for each stage. |

## Earlier map layers

The map was edited through 2023 and mixes installed, proposed and working positions. Layer names are copied from the map.

| Layer | Features | Reading |
|---|---|---|
| HMB Barrier Anchors | 45 points, 1 line | Initial 2023 anchors 1 to 32 and 51 to 63, with the *Main Barrier* line of about 669 m. |
| HMB Anchors Coordinates-Final.kmz | 1 multipoint | A single placemark named M1 holding 45 anchor positions. |
| Extension Anchors | 12 points, 1 line | Replacement and extension anchors such as 29B to 31B, and the *South Extension* line. Seven points carry a raw altitude artefact. |
| Extensión barrera norte | 1 point, 1 line | A northern extension path and tension anchor T1. |
| Tension Anchors | 2 points | Tension anchors T2 and T3. |
| v3-Anchor+points-extension+100-200m-Akumal.xlsx.gpx | 23 points, 4 lines | Version 3 proposal for a 100 to 200 m southern extension. |
| BarrierNavionicsMarkers.csv | 126 points | Chart plotter waypoints, including repeated visits to the same anchors. |
| V3 anchors Final-1.csv | 11 points | Final southern extension anchors with an F suffix. Five carry a recording date of 19 or 23 July 2023. |

The readings are interpretations. Names repeat across layers, so join on layer and name together. `kml_altitude_raw` copies a nonzero KML altitude unchanged and has no relation to water depth.

## Activity log

`installation-activity.csv` keeps field work on anchors, the barrier, surveys, removal and storage, and dealings with authorities. Purchasing, catering, vehicle and staffing rows are left out, along with names of individuals and private properties. `source_row` is the line number in the published sheet so any row can be traced back. Categories were assigned by keyword and are a convenience for filtering. Several sheet rows are out of date order and the table preserves the sheet order.

## Timeline

`precision` is `day` or `month`. `basis` says whether the event comes from a document, the activity log or the timeline on the project website. Events taken from the project timeline are the project's own account.

## Geometry

The stage geometry in `project-facts.json` follows the EX and IN numbering in 2022 and south-to-north order in 2023, then sums geodesic distances. The 2022 offshore line of 39 anchors is strongly curved, with a path of 1,014.9 m over a chord of 891.4 m. The July 2023 offshore line of 31 anchors is nearly straight on a bearing of 36°, with a path of 827.0 m over a chord of 805.5 m and a mean spacing of 27.6 m. Its 11 inshore anchors span 780.6 m.
