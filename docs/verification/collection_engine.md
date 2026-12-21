# Tender collection verification

The feasibility baseline is the repository's [portal assessment](../research/data_source_feasibility.md), [collection strategy](../research/data_collection_strategy.md), and [risk register](../research/data_source_risks.md). This run checked where the public interface actually disclosed tender data and where it showed a challenge.

## Results

| Source or path | Outcome | Real tenders inserted | Duplicates | Failed records |
| --- | --- | ---: | ---: | ---: |
| Rajasthan SPPP public Bid search | HTTP 200 returned a CAPTCHA form. The adapter recorded `blocked_by_portal` and stopped before submitting anything. | 0 | 0 | 0 |
| Rajasthan notices published in the Government of Rajasthan DIPR archive | Two official published notices were transcribed and imported on isolated MongoDB 8.0. | 2 | 0 | 0 |
| Replay of the same manual import | Existing records were recognized and no new versions were created. | 0 | 2 | 0 |

The Rajasthan homepage also responded. The linked NIB search and Invitation for Bid pages exposed CAPTCHA forms during inspection. No automated source delivered an authorized real tender listing. The manual sample includes [notice WSC2526WSOB02733](https://diprfile.rajasthan.gov.in/nitRelease/2753/2026/153-UT.pdf#page=3) and [notice TOU2526GSRC00100](https://diprfile.rajasthan.gov.in/nitRelease/1397/2026/68-Urgent.pdf#page=3). Their document URLs point to the published notices. They do not represent the complete bid document sets.

On each manual run, EMD amount and tender status were missing on both notices. Issuing organization and tender location were each missing on one. The remaining fields were populated from the cited pages. Publication, closing and opening dates were supplied without times and carry `date_only` precision. No current tender status or deadline time was inferred. The historical sample was loaded into a disposable database and was never seeded into the application database.

## Restricted or unsupported sources

| Source | Available path |
| --- | --- |
| GeM | Manual import. The research describes dynamic session-based results. No authorization for automated interaction was established during verification. |
| CPPP | Manual import. Official XML or bulk feeds require separate authorization. |
| Maharashtra, Gujarat, Karnataka, Tamil Nadu and Uttar Pradesh | Manual import. The research documents CAPTCHA, session restrictions or similar limits. |
| Rajasthan SPPP | Manual import. An optional one-page access probe records the access outcome and does not cross the CAPTCHA boundary. |
| data.gov.in | Outside the live-tender scope. Research found archival data only. |

## What the pipeline verifies

- The import accepts portal identifiers and official source URLs and normalizes text, dates, amounts, statuses and document links. Unknown and unreadable values are stored as null with separate field statuses.
- An identical snapshot updates the last-seen time without a new revision. A changed snapshot appends a version, and returning to an earlier snapshot creates another revision. Version reversion was verified separately using a labeled synthetic record.
- The immutable journal is written before updating the current record. Reimport reconciles an interrupted projection. Source-level leases serialize runs and allow a later job to mark a timed-out job as interrupted.
- The reusable static adapter accepts source-specific listing and detail parsers, follows approved URL paths, supports linked pagination and document discovery, and bounds requests. These behaviors are tested offline. A live portal adapter can be registered once an eligible listing layout and access path are verified.
- Admin endpoints expose source capabilities, job counts, missing fields, job events and tender revisions. Restricted and blocked sources produce no replacement data.
