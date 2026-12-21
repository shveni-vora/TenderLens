# Tender information extraction verification

## Labelled real notice sample

I checked the labels against one page from each of three official tender PDFs. The sample covers a digital financial notice, a portal-generated notice and a scanned notice with a noisy embedded text layer. Labels describe what is present on the selected pages. A field marked missing may appear elsewhere in the full PDF.

| Document | Page | Exact checks | Labelled values found correctly |
| --- | ---: | ---: | ---: |
| [Cochin Port Authority fire-fighting facility tender](https://cochinport.gov.in/uploads/tenders_attachments/tenders_attachment11776143093205627332.pdf#page=8) | 8 | 11 / 11 | 8 / 8 |
| [Jharkhand Forest Department technical agency RFP](https://forest.jharkhand.gov.in/admin/deptorders/departmental-orders_192.pdf#page=1) | 1 | 7 / 11 | 3 / 7 |
| [Rajasthan Tourism Department supply tender](https://diprfile.rajasthan.gov.in/nitRelease/1397/2026/68-Urgent.pdf#page=3) | 3 | 9 / 9 | 4 / 4 |
| **Total** | **3 pages** | **27 / 31 (87.1%)** | **15 / 19 (78.9%)** |

All **15 emitted values (100% precision on this sample)** matched the labelled normalized value and carried a citation to the expected source and page. Exact checks include 12 correctly reported absences. The four misses were the Jharkhand notice's EMD, minimum turnover, submission deadline and technical bid opening date. The embedded text split key labels and misread the year of bid opening. The engine left those fields unresolved.

| Field with a labelled value | Correct / labelled |
| --- | ---: |
| Estimated tender value | 2 / 2 |
| Earnest money deposit | 1 / 2 |
| Tender document fee | 2 / 2 |
| Minimum turnover | 1 / 2 |
| Contract duration | 2 / 2 |
| Pre-bid meeting date | 2 / 2 |
| Submission deadline | 2 / 3 |
| Bid opening date | 2 / 3 |
| Publication date | 1 / 1 |

The [label file](extraction_labels.json) records source URLs, PDF hashes, page numbers, and expected machine statuses and values. Save the three public PDFs with the filenames in that file, then run the evaluator from the repository root. It checks each SHA-256 and prints per-field counts and mismatches.

```powershell
.\backend\.venv\Scripts\python.exe scripts/evaluate_extraction.py "C:\path\to\sample-pdfs"
```

## Limitations

A separate MongoDB 8.0 check processed the official Rajasthan PDF and verified all 24 stored outcomes, the page citation, review persistence, and repeat-run idempotency.

This is a small development sample and has no held-out test split. It provides measured evidence for the nine fields with positive real labels. All 24 fields are covered by synthetic rule tests, which do not establish real-world extraction accuracy for the other fields. Results depend on document text and table quality. Scanned pages, missing page coverage, multilingual labels, mixed line layouts, and complex clauses can need manual review.

The engine compares scalar values and date order without choosing an authoritative corrigendum. It preserves multiple distinct text clauses for review and leaves differently formatted or ambiguous numeric values unresolved. Explicit security percentages are returned with their stated basis. The engine does not calculate a currency amount from a percentage or infer eligibility in the absence of evidence.
