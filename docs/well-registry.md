# Monthly Monitoring Well Registry

## Identity model

The monthly CSV has no official monitoring-well identifier. The registry therefore labels its IDs as inferred, never official or verified.

For rows with finite coordinates in geographic ranges and a non-empty `Type of Well`, the registry normalizes the well type by trimming surrounding whitespace and uppercasing it. It forms the deterministic key from the exact numeric latitude, exact numeric longitude, and normalized well type, encoded with Python's float hexadecimal representation and hashed with SHA-256. The API ID is `mwell_` plus the first 24 hexadecimal hash characters. Row ordering and unrelated administrative labels do not affect the ID. Coordinate or well-type changes produce a different ID; the registry does not auto-link the records.

Rows with missing, non-numeric, non-finite, or out-of-range coordinates, or a missing well type, are not assigned an ID. They are counted by the registry summary. All other original source columns are returned as `source_attribute_variants` on each registry entry and preserved row by row in history responses, alongside source row numbers. The source CSV is never edited.

## Identity review flags

Every ID is inferred and provisional. `identity_status` is one of:

- `inferred_unambiguous`: no detected conflicts in the currently loaded source. This is not an official or field-verified identity.
- `review_required`: one or more registry checks found a conflict. Such identities remain visible for inspection, but their monthly histories cannot be used by the prediction endpoint.

The registry flags review for conflicting administrative source labels under the same coordinate/type key, different well types at the same coordinate pair, distinct coordinates or well types sharing an administrative label on the same date, possible coordinate or well-type changes under the same dated administrative label, or multiple source rows for one inferred ID and date. These checks identify review candidates; they do not prove that a physical well moved, that two rows are duplicates, or that a source label is wrong.

The registry never uses Village + Block as an identity key and never merges history across different IDs. Since co-located wells, rounding, coordinate corrections, and missing official IDs can remain indistinguishable, manual verification or an authoritative source ID is required before treating an inferred ID as ground truth.

## Endpoints

- `GET /api/v1/wells?dataset=monthly&district=AJMER&status=inferred_unambiguous&limit=1000` lists registry entries. `district=all` includes all source districts; omit `status` to include review candidates.
- `GET /api/v1/wells/identity-status` returns global registry counts, including unregistered source rows.
- `GET /api/v1/wells/{well_id}/identity` returns the ID kind, status, conflicts, coordinates, type, and source attribute variants.
- `GET /api/v1/wells/{well_id}/observations?as_of_date=YYYY-MM-DD` returns that ID's original source rows in date order. The optional cutoff excludes later and invalid-date rows.
- `POST /api/v1/predictions` requires `well_id` for the monthly dataset. Unknown IDs return 404; review-required IDs return 409; no model still returns HTTP 501 with no prediction values.

The registry is loaded lazily and cached in the Flask process. Restart the backend after updating the source file so the in-memory registry is rebuilt. The current model integration remains pending until the teammate's real model and its validation metadata are supplied.
