# Drag and stiffness reference data

These experiments and catalogues describe analogous materials. None identifies the installed Half Moon Bay hardware or the retained seaweed on the net. They are kept separate from the [pilot configuration](../illustrative-reach.json). Regenerate the three CSVs with `just laboratory`. The [extraction code](../../src/barrier/laboratory.py) preserves the reference areas and documents the conversions.

## Sargassum patches

Yihui Wang (2025), [Data for Quantifying drag on floating Sargassum patches under combined air and water forcing, version 2](https://doi.org/10.6084/m9.figshare.30196081.v2), Figshare. The [original workbook](wang-sargassum-drag-v2.xlsx) is unchanged from [file 58191130](https://ndownloader.figshare.com/files/58191130). The [DataCite record](https://api.datacite.org/dois/10.6084/m9.figshare.30196081.v2) lists [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The workbook also includes air and combined forcing. See the [companion paper](https://doi.org/10.1029/2025JC023529).

[Patch measurements](patch-drag.csv) join the water cases W1–W4 in Figure 6 to Figure 7a and 7b by patch label and case. Forces and standard deviations are in newtons, speed in m/s. Reynolds numbers and drag coefficients are dimensionless. Each force has two reported coefficients because submerged frontal area and submerged side-view area differ. Speeds span 0.0334–0.1142 m/s. The test objects were floating patches. The pilot assumes a screen retaining weed and a much faster current. Substituting these coefficients directly would change the reference area and the flow regime.

## Net panels

[Measured panel drag](screen-drag.csv) transcribes five examples from [Liu et al., Computation 14, 4](https://doi.org/10.3390/computation14010004), sections 2–3. The study used a freshwater tow tank, a 0.5 m square net and simulated fouling. The net resistance excludes the frame. Divide twice the reported drag by water density, projected **outline** area and speed squared. On this basis the 0.90 m/s tests give Cd ≈ 0.314 at solidity 0.211 and 1.242 at 0.787. Solidity is the fraction of outline occupied by projected material. It differs from the fraction of draft covered by weed in the pilot.

For another area convention, [Tang et al. (2018), table 1 and equation 6](https://doi.org/10.1371/journal.pone.0192206) report a normal drag fit for knotless polyamide netting. A coefficient based on projected twine area must be multiplied by solidity to give a coefficient based on the outline. Do not extrapolate a clean-net fit to nearly solid panels. Additional comparisons include [hydroid fouling](https://doi.org/10.1371/journal.pone.0131051) and [wave loading on panels](https://doi.org/10.3389/fmars.2023.1132629).

## Rope and chain

[Rope table](rope-stiffness.csv) uses catalogue data for [Gleistein GeoTwist Polyester](https://gleistein.com/en/applications/watersports-performance/single-product/geotwist-polyester/) and [GeoTwin Polyester](https://gleistein.com/en/applications/superyacht/singe-product/geotwin-polyester/). The listed mass per 100 m is divided by 100. The published strains at 10% of breaking load are 0.04 and 0.02 respectively. The last two columns show possible secant EA = 0.10 × breaking load / strain, once with each break basis. These calculations are illustrative, with no selection of a basis or claim about the installed rope's cyclic stiffness. Breaking load and allowable working load are different properties.

As a separate check, the [OrcaFlex polyester fit](https://www.orcina.com/webhelp/OrcaFlex/Content/html/Ropewire%2CAxialandbendingstiffness.htm) gives EA ≈ 1.09 × 10⁶ d² kN with d in metres, about 528 kN at 22 mm. The pilot assumes 900 kN. Construction, bedding, load history, rate and water exposure matter. See [cyclic polyester measurements](https://doi.org/10.3390/jmse12081435).

For a hypothetical 12 mm studless chain, the catalogue estimates [19.9 d² tonnes/m](https://www.orcina.com/webhelp/OrcaFlex/Content/html/Chain%2CMechanicalproperties.htm) and [0.854 × 10⁸ d² kN](https://www.orcina.com/webhelp/OrcaFlex/Content/html/Chain%2CAxialandbendingstiffness.htm) give 2.866 kg/m and 12.30 MN. Here d is the steel bar diameter in metres. The pilot uses a different diameter to represent the displaced volume of the whole chain. Verify the link geometry, dry and submerged weight, stiffness, splices and end fittings before calibrating.

## Boom mechanics

Robert Schulze, [Oil Spill Response Performance Review of Booms](../../references/boom-response-schulze.pdf), Minerals Management Service, [BSEE source](https://www.bsee.gov/sites/bsee.gov/files/osrr-oil-spill-response-research/330aa.pdf). The cover permits redistribution. Appendix C covers boom forces and tow-test interpretation. Oil containment booms have different permeability, flotation and deployment geometry from this installation.
