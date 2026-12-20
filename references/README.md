# References

Public source material for the Half Moon Bay sargassum barrier. Photographs, filings, supplier sheets and project documents carry no stated reuse terms, so the repository records where each one lives and how to verify it. The files themselves stay outside version control.

The [CONABIO satellite metadata](arrecifesam-v4-metadata.pdf), [echo survey metadata](echo-soundings-metadata.pdf) and [Robert Schulze's boom study](boom-response-schulze.pdf) are included directly. The last is a [US Minerals Management Service report](https://www.bsee.gov/sites/bsee.gov/files/osrr-oil-spill-response-research/330aa.pdf) with explicit redistribution permission. See also the [laboratory measurements](../data/laboratory/README.md).

## Restore the files

```sh
direnv exec . python scripts/fetch_references.py
```

The command reads [manifest.json](manifest.json) and writes every file under `references/downloads/`, which Git ignores. Files already present with the right hash are skipped. Useful options include `--check` for an offline audit, `--force` to download again, `--list` to print the ids, and one or more ids to restore a subset. The script uses the Python standard library only. It converts Google Drive viewer links to direct downloads, follows the confirmation page Drive shows for large files, and rejects an HTML page returned in place of a PDF, image, KML or CSV.

## Manifest

Each entry in `files` has an id, a path under `references/downloads/`, a title, the document date, the public `url`, an optional `download_url`, the page where the link was found, a media type, the byte count, a SHA-256 hash and a short rights note. Entries with `"stable": true` must match the hash exactly. Entries with `"stable": false` are live Google documents or web pages whose bytes change between requests. Their hash records the snapshot retrieved on 2026-12-19. The `pages` list holds public pages that are linked for context and never downloaded.

Everything was retrieved without signing in on 2026-12-19.


## Design diagrams

| Date | Document | Local path | Id |
|---|---|---|---|
| 2020 to 2021 | [Okeanis Half Moon Bay installation diagram No1C with local bathymetry](https://static.wixstatic.com/media/fd8bb9_940f6695c81b4572a7e9036dae76102c~mv2.jpg) | `HMBOkeanisBarrier1C-Bathymetry.jpg` | `bathymetry-diagram-1c` |
| 2020 to 2021 | [Okeanis Half Moon Bay installation diagram No1C with 1,000 m line and 53 anchoring sets](https://static.wixstatic.com/media/fd8bb9_7c5323926ec94c368c0a7a9313afdc9a~mv2.png) | `diagrams/HMBOkeanisBarrier1C-HatchlingEgress.png` | `hatchling-egress-diagram-1c` |
| 2021 | [Aerial schematic of the proposed barrier line and northern hatchling egress path](https://static.wixstatic.com/media/fd8bb9_cecc9363477e44d8b6bb71b5b502f2d6~mv2.png) | `diagrams/HatchlingEgress.png` | `hatchling-egress-aerial` |
| 2023-07-15 | [Diagram of the reconfigured 700 m barrier with the 100 m south extension](https://static.wixstatic.com/media/fd8bb9_c94196084e1f4368be61e904619429b1~mv2.jpg) | `diagrams/july-2023-reconfigured-700m.jpg` | `reconfigured-700m-diagram` |

## Regulatory filings and responses

| Date | Document | Local path | Id |
|---|---|---|---|
| 2022-05-04 | [Emergency action notice and floating barrier protocol submitted to SEMARNAT, 62 pages with the 53 anchor UTM table and adhesive anchor data sheet](https://drive.google.com/file/d/1gUdv5cDFsrbcWnZGg7VQmSERWxIs4qUl/view) | `filings/semarnat-2022-05-barrier-protocol.pdf` | `semarnat-2022-barrier-protocol` |
| 2022-06-01 | [SEMARNAT Quintana Roo oficio 04/SGA/0885/2022 acknowledging the emergency barrier notice](https://drive.google.com/file/d/1P7E8BaWa1CHWK8nWfz0T6xB0OcHHs3bw/view) | `filings/semarnat-2022-06-01-oficio-04-SGA-0885-2022.pdf` | `semarnat-2022-oficio-0885` |
| 2022-06-03 | [CONANP Reserva de la Biosfera Caribe Mexicano oficio F00.9.-DRBCM/159/2022 with the 53 anchor UTM table](https://drive.google.com/file/d/1n41J6eTmQVovC3W1PhlqVJr4BZXqJtRk/view) | `filings/conanp-2022-06-03-oficio-DRBCM-159-2022.pdf` | `conanp-2022-oficio-159` |
| 2023-10-25 | [SEMARNAT Quintana Roo oficio 04/SGA/1777/2023 acknowledging the 2023 activity report](https://drive.google.com/file/d/1zWLhv7utEaGWuJ-Lwm93MjXVUPsQl-Sz/view) | `filings/semarnat-2023-10-25-oficio-04-SGA-1777-2023.pdf` | `semarnat-2023-oficio-1777` |
| 2023-05 | [Unofficial English translation of SEMAR Aviso Náutico 007/2023 announcing 775 m of barrier from 1 May to 31 October 2023](https://docs.google.com/document/d/e/2PACX-1vTDEWZ6wAefUf7mwvzDBMZJnpQwTQeHxS7WVARHLQmkG9Um3Asl0UV9U7485-wkaYVmbJJWQiT1ddKz/pub) | `filings/aviso-nautico-007-2023-translation.html` | `aviso-nautico-007-2023` |
| 2023-08-08 | [Informe de Actividades submitted to SEMARNAT, 20 pages with the 45 anchor coordinate table on PDF page 11](https://drive.google.com/file/d/1DwzZ_rq5k4Jz8wS9BU45DBI84oTmThVR/view) | `filings/semarnat-2023-08-08-activity-report.pdf` | `semarnat-2023-activity-report` |
| 2023-08-09 | [Transmittal of the August 2023 activity report to CONANP](https://drive.google.com/file/d/1iZ8C7HaZbWUG3MXG1UZz_Q7-0IRGCY0y/view) | `filings/conanp-2023-08-09-transmittal.pdf` | `conanp-2023-transmittal` |
| 2023-08-11 | [Transmittal of the August 2023 operations report to the Capitanía de Puerto de Playa del Carmen](https://docs.google.com/document/d/1hzuj7wfYrjqcRmg93GGx0zZ1xzG2oxNS/edit) | `filings/capitania-2023-08-11-transmittal.txt` | `capitania-2023-transmittal` |

## Project updates, log and historical map

| Date | Document | Local path | Id |
|---|---|---|---|
| 2023-06-23 | [Project update on the barrier reconfiguration and hurricane preparation](https://docs.google.com/document/d/e/2PACX-1vThxttjCyrmUI_82UIk6f6Hh156NCWwOPTGTWFWvuojWsW1Lluczj-mqBlx6Jsnvdat1MpZSIk5LwT8/pub) | `updates/2023-06-23-reconfiguration.html` | `update-2023-06-reconfiguration` |
| 2023-07-15 | [Project update on the 100 m south extension](https://docs.google.com/document/d/e/2PACX-1vT2jSp9DFuVWaLRGfLUYkg1kgBPZanagI9JEbNvO4sfeIUsPKhIwNP5273Eq5JclSR1ezRzvMb1Fx7D/pub) | `updates/2023-07-15-south-extension.html` | `update-2023-07-south-extension` |
| 2022-11-28 to 2024-11-05 | [Registro de Actividades Instalación Barrera HMB, daily log from 2022-11-28 to 2024-11-05](https://docs.google.com/spreadsheets/d/e/2PACX-1vT8deuYVxY2V3nzzsciEaVfvuWS61ftR_3b2isbvl0zrVgIkmfYhgB6M87055hvwNgcNM8m8fI-ghBm/pubhtml?gid=1870308901&single=true) | `updates/installation-activity-log.csv` | `activity-log` |
| 2023-06 to 2023-07-23 | [Google My Maps export HMB Anchor Coordinates, the earlier map with 2023 anchor, marker, tension and extension layers](https://www.google.com/maps/d/viewer?mid=1RyxsPt5YgOlWaPUDWyHlTTJGhuaWh7M) | `maps/hmb-anchor-coordinates-2023.kml` | `anchor-map-2023-kml` |
| 2021-07-17 | [Barrier versus beach removal comparison matrix](https://www.hmbsargassumproject.com/_files/ugd/fd8bb9_cee48f0d5e6a43cdaaab975298337e23.pdf) | `project/Barrier_vs_Beach_Removal.pdf` | `barrier-vs-beach-removal` |
| 2022-06 | [Project note comparing an oil boom with a mesh sargassum barrier](https://docs.google.com/document/d/1CUTdGWNkN4Xab4JhPC6lUY-_yXD9LkY1exXiEQgZO7s/edit) | `project/oil-boom-vs-mesh-barrier.txt` | `oil-boom-vs-mesh-barrier` |

## Supplier sheets and catalogue pages

| Date | Document | Local path | Id |
|---|---|---|---|
| 2020-07-17 | [Okeanis technical specification SP_01.1/PR_368.01, Debris Boom Okean-Net 1.30 m to 1.80 m including 18/150](https://www.hmbsargassumproject.com/_files/ugd/fd8bb9_9fdc9390262d4241ad8267faa61b8c91.pdf) | `vendor/SP_01.1-PR_368.02_DebrisBoom-OkeanNet.pdf` | `okeanis-okean-net-sheet` |
| 2020-01-10 | [Okeanis technical specification SP_01.2, Debris Boom Okean-Net 3.0 m to 5.0 m](https://www.hmbsargassumproject.com/_files/ugd/fd8bb9_a95e3ce147a343499e58b2b8ed4dcde8.pdf) | `vendor/SP_01.2-PR_353-DebrisBoom-OkeanNet_high.pdf` | `okeanis-okean-net-high-sheet` |
| 2020-01-13 | [Okeanis technical specification SP_01.5/PR_349.01, Okean-FloatNet](https://www.hmbsargassumproject.com/_files/ugd/fd8bb9_0031300b29d24b4f9a899ffa343b8716.pdf) | `vendor/SP_01.5_PR_349.01-Okean-FloatNet.pdf` | `okeanis-floatnet-sheet` |
| 2026-12-19 | [Okeanis current catalogue page for Okean-FNet](https://okeanisbarriers.com/index.php/products-2/debris-barriers/okean-fnet/) | `vendor/okean-fnet-catalogue.html` | `okeanis-web-fnet` |
| 2026-12-19 | [Okeanis current catalogue page for Okean-HybridNet](https://okeanisbarriers.com/index.php/products-2/debris-barriers/okean-hybridnet/) | `vendor/okean-hybridnet-catalogue.html` | `okeanis-web-hybridnet` |
| 2026-12-19 | [Okeanis current catalogue page for Okean-FloatNet](https://okeanisbarriers.com/index.php/products-2/debris-barriers/okean-floatnet/) | `vendor/okean-floatnet-catalogue.html` | `okeanis-web-floatnet` |

## Photographs

| Date | Document | Local path | Id |
|---|---|---|---|
| 2023-05-19 | [Close view of the installed Okean-Net barrier and mooring buoys](https://static.wixstatic.com/media/fd8bb9_451584356ad245158d5acf797f2351f4~mv2.jpg) | `photos/installation-2023-05-19.jpg` | `photo-installation-2023-05` |
| 2023-06 | [Overhead view of the offshore segment deflecting sargassum](https://static.wixstatic.com/media/fd8bb9_f35ba00da977432c94448790ca58f30b~mv2.jpg) | `photos/drone-2023-06.jpg` | `photo-drone-2023-06` |
| 2021 | [Mesh barrier retaining sargassum, thumbnail from the project barrier page](https://static.wixstatic.com/media/fd8bb9_226ba74a41534c2fbfb7d22ddafccf7d~mv2.jpg) | `photos/BarrierWithSargassum.jpg` | `photo-barrier-with-sargassum` |
| 2021 | [Okeanis mesh boom product photograph](https://static.wixstatic.com/media/fd8bb9_feaca3ba46f9477ea6fa877baa87dfe9~mv2.jpg) | `photos/OkeanisMeshBoom.jpg` | `photo-okeanis-mesh-boom` |

## Context pages

- [Half Moon Bay Sargassum Project, barrier page](https://www.hmbsargassumproject.com/barrier)
- [Half Moon Bay Sargassum Project, Okeanis barrier page](https://www.hmbsargassumproject.com/okeanis-barrier)
- [Half Moon Bay Sargassum Project, news and project updates](https://www.hmbsargassumproject.com/news-project-updates)
- [Project newsletter, May 2023 installation](https://shoutout.wix.com/so/5dOUpvl6i?languageTag=en)
- [Project newsletter, June 2023 reconfiguration](https://shoutout.wix.com/so/81OZbYy9J?languageTag=en)
- [Project newsletter, July 2023 south extension](https://shoutout.wix.com/so/77ObQvyQ7?languageTag=en)
- [Earlier Google My Maps layer set, HMB Anchor Coordinates](https://www.google.com/maps/d/viewer?mid=1RyxsPt5YgOlWaPUDWyHlTTJGhuaWh7M)
- [Published daily activity log](https://docs.google.com/spreadsheets/d/e/2PACX-1vT8deuYVxY2V3nzzsciEaVfvuWS61ftR_3b2isbvl0zrVgIkmfYhgB6M87055hvwNgcNM8m8fI-ghBm/pubhtml?gid=1870308901&single=true)
- [Okeanis debris barrier catalogue](https://okeanisbarriers.com/index.php/products-2/debris-barriers/)

## Publisher metadata kept in this directory

- [arrecifesam-v4-metadata.pdf](arrecifesam-v4-metadata.pdf) is the CONABIO metadata record published with the satellite bathymetry map of the Mexican Caribbean, [doi:10.6084/m9.figshare.17868773.v4](https://doi.org/10.6084/m9.figshare.17868773.v4).
- [echo-soundings-metadata.pdf](echo-soundings-metadata.pdf) is the CONABIO metadata record published with the in-situ shallow water bathymetry data, [doi:10.6084/m9.figshare.16727683.v2](https://doi.org/10.6084/m9.figshare.16727683.v2).

## Data extracted from these sources

Coordinates, dates and specification values are facts and live in [data/history](../data/history/README.md). That directory holds the 2022 proposal anchors, the July 2023 anchors, every layer of the earlier public map, the installation activity log, a dated timeline and a file of project facts. All of it is historical. Current positions live in `data/site`.

## Provenance notes

- The 2022 anchor table appears in both the SEMARNAT protocol and the CONANP oficio. The CONANP copy has selectable text and was used for transcription.
- The July 2023 anchor table is on PDF page 11 of the activity report, printed page 6. The transcription was checked against the page image.
- The earlier map export contains 228 placemarks in eight populated layers. Seven points carry a nonzero altitude between 48 and 216, a receiver artefact unrelated to water depth.
- The published activity log names individuals and private properties. The extracted table omits logistics rows and those names.
- The project updates end with volunteer contact lists. Those lists appear nowhere in this repository.
- Catalogue pages on the Okeanis website describe the current product range, whose names and ratings differ from the 2020 sheets hosted by the project.
- The project website mentions a November 2023 operations report and later annual reports. No direct public link to a technical version was found, so they are absent from the manifest.
