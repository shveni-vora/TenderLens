# Business-to-tender matching verification

## Scoring and eligibility

Relevance measures how closely the tender aligns with the business profile. It does not estimate the likelihood of winning or confirm eligibility.

| Dimension | Default points | Calculation |
| --- | ---: | --- |
| Industry | 25 | Fraction of the profile industry's distinct keywords present in the classified or recorded tender industry and category. |
| Products and services | 30 | Best fraction of a supplied capability's distinct keywords found in the tender title, known categories or validated scope and specification text. |
| Technical capabilities | 20 | Best fraction of a supplied technical capability's distinct keywords found in validated technical, scope, service or delivery text. |
| Preferred geography | 10 | Full credit for an exact normalized preferred location or comma-separated location component. |
| Preferred tender value | 15 | Full credit when the INR tender value satisfies the configured lower and upper bounds, inclusive. A single configured bound is sufficient. |

Multiply each fraction by its configured weight, round each contribution to two decimal places and add the five contributions. Missing signals contribute zero. Weights are whole percentages and must total 100. Normalization uses Unicode case folding, token cleanup and a small alias dictionary. It does not infer equivalent products, business capacities, or city-to-state relationships.

Eligibility is evaluated separately. A failed mandatory check produces **Does not meet requirements** regardless of relevance. If there are no failures, any unresolved requirement produces **Requires verification**. **Meets verified requirements** requires every mandatory check to be supported and matched or explicitly marked inapplicable, with no incomplete document coverage. Profile information is supplied by the customer. The engine does not authenticate certificates or financial statements.

The annual turnover and years-of-experience checks compare compatible numeric values. Historical averages, specialized work histories, conditional registrations, equivalencies and exemptions require manual verification. Certificate and registration checks compare recognized identifiers against the profile. An undeclared identifier or unclear validity is a verification gap. Explicit operating-state restrictions can be compared with a declared state list. Optional location preferences never determine eligibility. Tender-specific project experience, qualifications and explicit bidder obligations are shown with their evidence when available. The obligation scan checks the first 18 useful pages, up to 5,000 characters per page and five quoted obligations, so it does not replace reading the complete notice.

## Candidate selection and cache

The active list queries real, published-version tenders using an indexed registry deadline. It excludes closed, awarded, cancelled, archived or draft tenders. Date-only deadlines remain in the candidate list through the stated Indian calendar date and the UI labels the unspecified time. An unresolved deadline conflict or an earlier verified deadline can remove a candidate after reviewing its current evidence. Registry deadlines drive the initial window, so a documented extension still needs to be reflected in the collected record. An explicit filter includes expired records and records without a verified deadline for review.

The engine loads version, document, reviewed extraction and available classification data in batches for the candidate window. It scores at most `MATCH_CANDIDATE_LIMIT` candidates per request, which defaults to 100. Relevance and eligibility filters apply within that window, and failed cases appear after the other statuses. Cached matching is scoped to the customer's business and tender. Its fingerprint includes effective profile inputs, tender revision, document generations, review decisions, weights, and matcher version. The deadline is rechecked on each request.

## Verification using official tenders

The three profiles in the [sample](matching_sample.json) are fictional. The tender titles, selected pages, amounts and requirements come from official procurement PDFs. The sample checks relative relevance and the treatment of incomplete eligibility evidence, not the outcome of submitted bids.

| Fictional business | Highest-relevance tender | Score | Eligibility |
| --- | --- | ---: | --- |
| Regional IT supplier | [Rajasthan Tourism computer items and toner tender](https://diprfile.rajasthan.gov.in/nitRelease/1397/2026/68-Urgent.pdf#page=3) | 70 / 100 | Requires verification |
| Fire systems contractor | [Cochin Port firefighting facility tender](https://cochinport.gov.in/uploads/tenders_attachments/tenders_attachment11776143093205627332.pdf#page=8) | 80 / 100 | Requires verification |
| Environmental advisory firm | [Jharkhand Forest Department technical agency RFP](https://forest.jharkhand.gov.in/admin/deptorders/departmental-orders_192.pdf#page=1) | 65 / 100 | Requires verification |

All three expected tenders ranked first for their respective profiles across nine pairings. All nine pairings required verification with the selected-page coverage. For Cochin, the relevance score included the fire systems service overlap, location and value preferences. The cited bidder obligations included a digital signature clause on [page 3](https://cochinport.gov.in/uploads/tenders_attachments/tenders_attachment11776143093205627332.pdf#page=3). The applicable historical turnover threshold still required evidence for the named financial years.

The contract tests separately verify a synthetic case with 100 relevance points and a failed mandatory turnover check. They also cover missing and conflicting data, archive and score filters, per-customer isolation, citations and cache invalidation. The sample is too small for a general ranking or eligibility accuracy claim.

A separate MongoDB 8.0 check imported the official Rajasthan notice and verified default deadline exclusion, archive matching, cache reuse and invalidation after a profile change.

Save the public PDFs under the filenames in the sample, then run this command from the repository root. It checks the official PDF hashes before comparing the nine pairings.

```powershell
.\.venv\Scripts\python.exe scripts/evaluate_matching.py "C:\path\to\sample-pdfs"
```
