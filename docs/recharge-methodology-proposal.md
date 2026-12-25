# Ajmer aquifer recharge planning: methodology proposal

**Status:** proposed workflow; no suitability scores, recommendations, or maps generated  
**Scope:** selected locations in Ajmer district, Rajasthan  
**Prepared:** 18 December 2026

## Purpose and current status

This proposal describes how the project could develop a transparent recharge screening workflow once suitable spatial evidence is acquired and validated. It is not an operational assessment and does not identify suitable sites. The application currently reports recharge assessment as pending because the required validated spatial layers are not integrated.

The companion [recharge data inventory](recharge-data-inventory.md) finds plausible official sources for regional geology, soil resources, geomorphology, terrain, hydrological boundaries, and historical rainfall. Ajmer-specific downloadability and metadata remain unresolved for several sources. No data have been downloaded or scored.

## Evidence required

| Evidence | Potential role | Conditions before analytical use |
|---|---|---|
| Geology/lithology and aquifer information | Context for aquifer material, mapped structures, and plausible recharge pathways | Confirm GSI layer legend, scale/date, Ajmer coverage, and meaning of mapped features. Add authoritative aquifer properties where available; mapped lithology alone cannot establish transmissivity or storage. |
| Soil type/texture and soil depth | Broad infiltration and runoff context | Confirm mapping scale/units; seek measured infiltration or hydraulic conductivity and field soil depth at candidate sites. Treat map classes as proxies. |
| Geomorphology | Landform context such as valley fills, alluvial plains, pediments, or other mapped units | Confirm class definitions, imagery date, mapping unit, and Ajmer coverage. Regional classes require site verification. |
| DEM and derived terrain | Elevation, slope, flow paths, catchments, and terrain screening | Validate vertical datum, artifacts, vegetation/building effects, resolution, and projection. Document slope/flow algorithms and parameters. |
| Drainage network and watershed boundaries | Hydrologic connectivity and catchment context | Check scale, completeness, topology, ephemeral channels, boundary delineation, and field/current imagery. Do not infer stream permanence from line geometry. |
| Historical rainfall | Seasonal and interannual water-availability context | Validate period, missing dates, grid coordinates, and aggregation. A 0.25° grid is regional evidence, not a site rain gauge. |
| Additional constraints needed for defensible siting | Land cover/use, groundwater level/depth, water quality, aquifer properties, contamination, protected areas, infrastructure, land ownership/permissions, and engineering constraints | Identify authoritative and current sources; establish the decision context and relevant regulatory/engineering criteria before screening. These are not covered fully by the current inventory. |

## Proposed workflow

### 1. Define the decision and spatial unit

Clarify whether the first output is district-scale screening, watershed prioritization, or candidate structure-site investigation. Select the analysis unit only after comparing the resolution and scale of all accepted layers. Do not publish a fine-grid result whose apparent detail exceeds the coarsest controlling evidence. Where evidence differs in scale, report that limitation and consider separate regional and local analyses.

### 2. Acquire and register source data

For each layer, record provider, exact product and version, retrieval date, source URL, license/attribution, native date, coverage, scale/resolution, CRS/datum, format, file size, and checksum. Preserve source files read-only. Keep derived data separately and document each transformation. Do not download large products until the AOI-specific size has been reported and approved.

### 3. Validate before processing

- Confirm the layer covers the Ajmer pilot AOI and that metadata matches the actual file.
- Validate geometry, topology, coordinate ranges, CRS, datum, no-data values, duplicate features, and units.
- Check class legends and the distinction between observed, interpreted, and model-derived features.
- Check dates and positional accuracy against current authoritative imagery or field evidence where appropriate.
- Retain an issue log; flag suspicious records rather than silently dropping or repairing them.
- Keep categorical layers categorical when resampling; document the method and avoid implying newly created detail.

### 4. Build hydrologic and thematic evidence layers

Derive slope and, if justified by DEM quality, flow direction/accumulation using a documented algorithm in a suitable projected CRS. Reconcile mapped drainage and watershed boundaries with terrain, imagery, and available local knowledge. Summarize geology, soil, geomorphology, and rainfall at the chosen decision unit, keeping each theme's native scale and uncertainty visible.

Rainfall should be summarized for explicit, justified periods (for example, seasonal totals or long-term context) only after checking missingness and comparability. Do not use a gridded rainfall cell as a point observation for a well or site.

### 5. Separate mandatory constraints from suitability criteria

Before any ranking, identify statutory, safety, water-quality, land-access, engineering, and environmental exclusions using current authoritative rules and data. Separate these binary constraints from criteria that describe relative recharge potential. A high relative score must never override an exclusion or be presented as proof of feasibility.

### 6. Select and document a transparent assessment method

If an assessment is justified, use an explicit, reviewable multi-criteria method with domain experts and relevant authorities. Publish each criterion's source, interpretation, transformation, direction, class thresholds, missing-data handling, and weight rationale. No weights or thresholds are proposed here because Ajmer data and local validation are not yet available. If expert weights are used (for example, an AHP-derived set), publish the elicitation method and consistency/sensitivity checks; do not describe the resulting index as a validated probability of recharge success.

Include an uncertainty/evidence-quality view. Mark areas with missing, old, coarse, or conflicting layers as unknown or lower-confidence rather than filling gaps with invented values. Compare alternative defensible weights and thresholds to show how rankings change.

### 7. Validate independently before recommendations

Validate map interpretations with field checks and site-specific investigations, including soil infiltration/hydraulic tests, geology/aquifer review, drainage observations, and engineering assessment as appropriate. Where structures already exist, use independently documented outcomes and monitoring to evaluate the screening method. Groundwater response must be interpreted with rainfall, pumping/withdrawal, and other relevant drivers; a post-structure water-level change alone does not prove causation.

For any later predictive or outcome model, use time-aware validation and prevent future information leakage. Keep monthly and quarterly groundwater measurements separate unless their measurement semantics and units are verified.

## Reporting requirements for a future assessment

A future report or UI should show:

- the exact study boundary, spatial decision unit, and map scale;
- source, version/date, resolution/scale, license, and limitations for each layer;
- method, criteria, weights/thresholds, exclusions, transformations, and missing-data rules;
- evidence coverage and uncertainty, including unassessed areas;
- distinction between observed source data, derived layers, and any later model output;
- field-validation status and the limits on interpreting a screening result;
- no claimed accuracy, recharge volume, or success probability unless independently measured and validated.

## Readiness decision

Proceed first with metadata-only checks for Ajmer coverage in GSI BHUKOSH/NGDR, ICAR-NBSS&LUP, NRSC Bhuvan, India-WRIS/OGD, and IMD. Prioritize a small, documented DEM tile set and a regional rainfall extract only after exact coverage and sizes are known and approved. Resolve the Ajmer soil GIS gap and obtain aquifer/groundwater and land-use constraints before designing criteria. Until those gates and validation are complete, the appropriate product state remains **assessment pending**; no recharge score or site recommendation should be shown.
