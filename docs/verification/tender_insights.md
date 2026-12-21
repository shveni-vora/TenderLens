# Tender classification and summarization verification

## Results on official tender pages

The development sample uses one manually reviewed page from each of three official tender PDFs. The [classification labels](insights_labels.json) include the tender title and, where supplied, the department as transcribed registry metadata. The [field labels](extraction_labels.json) pin the PDF hashes and page numbers and contain the expected summary facts.

| Measurement | Result |
| --- | ---: |
| Exact classification label sets across six dimensions per tender | 16 / 18 (88.9%) |
| Correct emitted non-placeholder classifications | 12 / 12 (100% precision) |
| Correct classifications out of all expected non-placeholder labels | 12 / 14 (85.7% recall) |
| Exact summary field checks, including correctly omitted fields | 27 / 31 (87.1%) |
| Correct normalized facts out of all labelled summary values | 15 / 19 (78.9% recall) |
| Unique output claims with citations that matched the source inputs | 19 / 19 |

The location classifier missed NTB Jetty and Jharkhand. Both are mentioned in narrative descriptions without a supported location label in the input. The four omitted summary facts were the Jharkhand notice's EMD, minimum turnover, submission deadline and bid opening date. The underlying extractor left those values unresolved because the embedded text layer split labels or misread characters.

A separate MongoDB 8.0 check verified classification, a page-cited summary, cache reuse, and cache invalidation after a review decision using the official Rajasthan PDF.

## Generated examples

- **Cochin Port Authority** produced *Construction and Infrastructure*, *Construction and installation*, and *Works*. Its automatically generated card reported an estimated value of **INR 207,843,934.00** and a submission deadline of **2026-05-05 at 15:00**. The financial and eligibility sections reported **INR 4,905,200.00** EMD and **INR 62,354,000.00** minimum turnover. [Official tender, page 8](https://cochinport.gov.in/uploads/tenders_attachments/tenders_attachment11776143093205627332.pdf#page=8)
- **Rajasthan Tourism** produced *Information Technology*, *IT equipment and consumables*, *IT support and maintenance*, and procurement type *Goods*. The card reported **INR 980,000.00** and a submission date of **2026-01-29**. The page gave no submission time. [Official tender, page 3](https://diprfile.rajasthan.gov.in/nitRelease/1397/2026/68-Urgent.pdf#page=3)
- **Jharkhand Forest Department** produced *Professional Services*, *Consulting and assessment*, and *Services*. The summary reported the **INR 5,000.00** tender document fee and the **2025-11-21 at 11:30** pre-bid meeting. A separate example on page 5 surfaced the authority's stated right to reject proposals without giving a reason as a cited key condition. Page 5 is outside the scored sample. [Official tender, page 1](https://forest.jharkhand.gov.in/admin/deptorders/departmental-orders_192.pdf#page=1) · [Page 5](https://forest.jharkhand.gov.in/admin/deptorders/departmental-orders_192.pdf#page=5)

## Reproduction and limitations

Save the three public PDFs using the filenames in the classification labels and run this command from the repository root. The evaluator validates their hashes and prints the individual results and mismatches.

```powershell
.\.venv\Scripts\python.exe scripts/evaluate_insights.py "C:\path\to\sample-pdfs"
```

The sample is small and has no held-out split. The reported classification scores reflect three industries and do not establish accuracy for the rest of the taxonomy. The summary field scores cover nine field types with positive labels. Citation matching checks that the referenced text occurs in the verified PDF page or supplied registry metadata. It does not establish the completeness of a tender summary.

The engine uses English dictionaries and conservative location and department rules. Unsupported categories are labelled Unclassified. It uses explicit tender-version metadata and validated page evidence. Scanned, unresolved and contradictory fields can leave summary sections empty. Key conditions are ranked source excerpts, and the engine does not infer risk severity. The available labelled sample was insufficient to train or evaluate a reliable machine learning classifier.
