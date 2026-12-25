# Ajmer spatial data acquisition and validation report

**Checked:** 18 December 2026  
**Study area:** Ajmer district pilot, Rajasthan  
**Acquisition result:** no source datasets downloaded; no spatial layers validated locally

## Summary

The existing inventory and methodology proposal were read, along with `AGENTS.md`. `data/raw/spatial/` did not exist at the start of this work. The official providers below expose credible candidate sources, but none met all of the requested conditions for an unattended download: verified Ajmer coverage, analysis-ready format, applicable use terms, and a known appropriate file size. No dataset was downloaded, no source file was changed, and no score or map was produced.

The best current candidates are Copernicus DEM GLO-30 for terrain, GSI NGDR for geology, NRSC Bhuvan for geomorphology, ICAR-NBSS&LUP/Bhoomi for soil, OGD/NWIC for hydrological boundaries, and IMD for gridded rainfall. Several are likely useful at regional screening scale, but the sources differ substantially in access and effective resolution. National or state coverage does not by itself prove adequate local detail.

## Source-by-source acquisition decision

| Priority layer | Best authoritative candidate and verified facts | Ajmer adequacy and validation status | Acquisition decision / proposed path |
|---|---|---|---|
| **DEM** | Copernicus Data Space, [Copernicus DEM](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM): GLO-30 has global coverage, 30 m grid spacing, 1° × 1° DGED/DTED tiles, GeoTIFF/DTED formats, horizontal WGS84 (EPSG:4326), vertical EGM2008 (EPSG:3855), and a free license with attribution. Acquired primarily 2011–2015; latest listed release 2024_1 (July 2024). It is a DSM, including vegetation and buildings. | Global coverage includes the region, but Ajmer tile identifiers and exact AOI overlap have not yet been checked against an official district boundary. The source portal does not provide a verified size for the specific tile packages in the metadata reviewed. No local file exists to inspect for CRS, no-data, coverage, or integrity. | **Hold for size review/approval.** Identify intersecting tile IDs and exact package sizes, then report before downloading. Proposed source location: `data/raw/spatial/dem/cop-dem-glo30/`. Slope would be derived later from a validated DEM; no slope file is acquired now. |
| **Geology / lithology** | GSI, [NGDR](https://geodataindia.gov.in/guestuser?geosmart=1) exposes map-service/layer groups including Geology, with GSI help material showing Geology 2M, 50K and 25K categories. GSI's applicable Data Sharing and Accessibility Policy and NGDR terms govern access. | The portal is authoritative, but public layer presence does not establish that an Ajmer 1:50,000 lithology file is downloadable or that its coverage, date, CRS, file format, license, and size are suitable. Portal map display is not accepted as an analysis dataset. No local validation possible. | **Hold pending layer metadata and access/terms.** Request or verify an exact Ajmer layer/export, then report package size before acquisition. Proposed location: `data/raw/spatial/geology/`. |
| **Geomorphology** | NRSC Bhuvan [data store](https://bhuvan-app1.nrsc.gov.in/2dresources/bhuvanstore2.php) lists geomorphology at 1:50,000, availability 2005–06, metadata, and WMS/WMTS services. Its technical document describes a mapped vector database and warns that boundaries may not be reliable at larger scales; commercial exploitation/use of project IP requires consultation with NRSC. | Bhuvan has a Rajasthan thematic layer, but the available store record lists metadata and map services, not a confirmed Ajmer GIS download package. The old imagery date and mapping scale limit local/site use. WMTS imagery is visualization, not an analysis-ready GIS source. No local geometries available to validate. | **No download.** Obtain an authorized analytic-format package and its Ajmer extent, CRS, size, and specific terms before acquisition. Proposed location: `data/raw/spatial/geomorphology/`. |
| **Soil type / texture** | ICAR-NBSS&LUP's [Remote Sensing Application](https://icar-nbsslup.org.in/remote-sensing-application-rsa/) states that Ajmer is among districts whose 1:50,000 District Soil Information System was digitized. ICAR also describes a Rajasthan soil resource map at 1:250,000 and thematic layers including texture. The [Bhoomi Geoportal](https://bhoomigeoportal-nbsslup.in/) is the soil GIS access route cited by ICAR materials. | This is the strongest Ajmer-specific evidence found for mapped soils. It establishes that an Ajmer district GIS database was developed, but not that the portal currently exposes an accessible downloadable package, its current version/date, CRS, format, file size, or reuse terms. A 1:50,000 soil map remains regional evidence and requires site-scale soil testing. No local file to validate. | **Hold pending portal/product access and metadata.** Request the Ajmer 1:50,000 DSIS soil/texture layer and confirm exact terms and size. Proposed location: `data/raw/spatial/soil/`. |
| **Drainage / watershed boundaries** | Ministry of Jal Shakti / NWIC, [OGD Hydrological Boundaries](https://data.gov.in/catalog/hydrological-boundaries) lists India basin, sub-basin, and watershed shapefiles in a downloadable ZIP. Catalogue says NDSAP release, published/updated 28 September 2022, and **file size 16 MB**. | National hydrological boundaries likely provide broad watershed context; exact hierarchy, Ajmer intersecting units, scale, CRS, date of source geometries, and local-channel suitability are not specified in the accessible catalogue record. No local file to inspect topology or coverage. | **Approval required before download** under the project instruction for large downloads. Proposed source: OGD ZIP, 16 MB; proposed destination: `data/raw/spatial/hydrology/ogd_hydrological_boundaries.zip`. Ask to download this national package or approve an alternative extraction workflow if the provider offers one. |
| **Historical rainfall** | IMD Pune, [0.25° daily gridded rainfall NetCDF](https://imdpune.gov.in/cmpg/Griddata/Rainfall_25_NetCDF.html): 1901–2024, 0.25° grid, mm, 135 × 129 India grid, yearly files (365/366 daily records), NetCDF option. IMD asks publications to cite Pai et al. (2014) and includes a data accuracy disclaimer. | India extent includes Rajasthan, but exact Ajmer cell coverage should be checked after retrieval against an authoritative AOI boundary. Grid spacing is roughly 27.8 km north–south and is only suitable for broad regional/seasonal context, not site rainfall. The page does not identify an EPSG CRS or give a license/redistribution statement or the exact annual NetCDF byte size. | **Approval required before any annual file download** because exact file size is not published. A storage estimate for a 4-byte-value annual payload from the published grid and day counts is 25,425,900 bytes (365 days) / 25,495,560 bytes (366 days), excluding NetCDF overhead; this is a calculated estimate, **not** the provider's file size or confirmed NetCDF encoding. Proposed path: `data/raw/spatial/rainfall/imd_0p25_daily/`. First inspect the selected year's actual size and terms, then request approval. |

### Size and approval gate

The OGD national hydrological-boundaries archive is 16 MB according to its catalogue and is not downloaded pending approval. The IMD annual file size is not stated by the provider; the approximate payload figures above are storage estimates only and do not substitute for a `Content-Length` or actual file size. Copernicus DEM tile package sizes were not available in the provider metadata reviewed. Before any such download, identify the exact product/tile/year and report the actual provider-advertised size (or clearly label it as an estimate), source, and destination for approval.

GSI, NRSC geomorphology, and ICAR soil data are not cleared for download because the exact Ajmer package, format, current terms, and size have not been verified. A web map, WMS, or WMTS response is not to be saved and represented as an authoritative source GIS dataset.

## Local validation performed

- Confirmed `data/raw/spatial/` was absent before this task.
- Confirmed there were no existing spatial source files to overwrite or validate.
- Created the spatial data directory and a manifest that records candidates as pending and has an empty `downloaded_files` list.
- No CRS, extent, raster no-data, feature geometry, checksum, or source-file integrity test can be reported because no source dataset was downloaded. These are explicitly pending, not passed.
- Existing groundwater CSV files were not read or modified during this acquisition assessment.
- Backend, frontend, and dashboard code were not changed.

## Next acquisition sequence

1. Obtain approval for the 16 MB national OGD hydrological-boundaries ZIP, if it is acceptable to retain the whole official source package.
2. Resolve actual Ajmer Copernicus DEM tile IDs and package sizes; request approval once known.
3. Resolve the actual annual IMD NetCDF size and use terms; request approval for the selected year(s).
4. Ask GSI/NGDR, NRSC, and ICAR-NBSS&LUP for or locate the exact Ajmer analysis-ready packages, layer metadata, license, and sizes.
5. After approved downloads, preserve originals and validate checksums, archive integrity, CRS, AOI intersection, missing data, and vector geometry validity. Derive slope only from a validated DEM, recording algorithm and CRS.

No suitability calculation or recharge map should be generated until data acquisition and validation gates are complete.

## Provider references

- [Copernicus DEM product page](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM)
- [GSI NGDR map access](https://geodataindia.gov.in/guestuser?geosmart=1) and [NGDR terms](https://geodataindia.gov.in/terms-and-conditions)
- [NRSC Bhuvan Store](https://bhuvan-app1.nrsc.gov.in/2dresources/bhuvanstore2.php) and [geomorphology technical document](https://bhuvan-app1.nrsc.gov.in/2dresources/thematic/gm/gm.pdf)
- [ICAR-NBSS&LUP district soil database description](https://icar-nbsslup.org.in/remote-sensing-application-rsa/) and [Bhoomi Geoportal](https://bhoomigeoportal-nbsslup.in/)
- [OGD hydrological boundaries catalogue](https://data.gov.in/catalog/hydrological-boundaries)
- [IMD daily rainfall NetCDF](https://imdpune.gov.in/cmpg/Griddata/Rainfall_25_NetCDF.html)
