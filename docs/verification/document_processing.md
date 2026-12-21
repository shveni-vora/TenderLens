# Tender document processing verification

## Official notice sample

The document worker retrieved the two PDF links from the [verified collection sample](rajasthan_notice_sample.json). It streamed the files from the Government of Rajasthan DIPR archive, computed SHA-256 digests, and processed them in isolated PyMuPDF subprocesses. The original PDFs were stored in a temporary directory. The document and page validators, evidence records, and lifecycle logs were verified against local MongoDB 8.0.

| Notice | Bytes | Pages with usable text | Pages flagged for OCR or manual review | Final status |
| --- | ---: | ---: | ---: | --- |
| [WSC2526WSOB02733](https://diprfile.rajasthan.gov.in/nitRelease/2753/2026/153-UT.pdf#page=3) | 1,650,500 | 0 of 3 | 3 | Requires review |
| [TOU2526GSRC00100](https://diprfile.rajasthan.gov.in/nitRelease/1397/2026/68-Urgent.pdf#page=3) | 669,573 | 1 of 3 | 2 | Requires review |

- Downloads succeeded for **2 of 2 PDFs**. The SHA-256 digests were `bc331831b81fb9ae4175a39cffd321323f8893080be882e321a45e984f57ffdb` and `faf6bd8255a2cd1ac65c3784a0cbccb854b643718853c1838e740f65b0f0e4a0`, respectively.
- **1 of 2 PDFs (50%)** yielded any native text. **1 of 6 pages (16.7%)** yielded usable native text. **0 of 2 PDFs** were fully extracted. Both jobs ended in review and five pages were explicitly flagged.
- Tourism page 3 yielded 1,447 normalized characters, three heading candidates, and three table candidates. The engine did not verify the semantic meaning of their contents.
- The small sample contains scans and a mixed PDF. These rates describe this sample only.

## Automated coverage and limits

The tests cover digital text and table extraction, scanned and blank pages, encryption, corrupted files, page and text limits, duplicate content, download rejection, bounded retries, admin processing, and evidence references. The tests also verify that a link carried into a new tender version is rediscovered so the engine can detect changed bytes at the same URL.

The downloader only accepts HTTPS PDF URLs under configured, reviewed public prefixes and rejects access redirects, unsupported content, and private destinations. It verifies signatures, hashes, and advertised response lengths when present. It does not submit forms, fetch session-bound links, or run OCR. Before adding a prefix, verify that public automated document downloads are permitted there.

Heading detection matches a small set of common procurement labels. Complex reading order, broken text encoding, borderless tables, and tables spanning pages may need review. Table extraction is capped and heuristic. The image-area check flags likely scans and cannot guarantee recognition of every page that needs OCR. Pages beyond configured limits remain unprocessed with an explicit review code. [PyMuPDF text extraction](https://pymupdf.readthedocs.io/en/latest/classes/page/text.html) · [PyMuPDF table extraction](https://pymupdf.readthedocs.io/en/latest/classes/page/tables.html)

Configure a private shared volume if API workers run on multiple machines. The extraction subprocess has a wall-clock timeout and input and output limits. Production isolation should also set operating-system memory and CPU limits for the service. Files stay outside MongoDB and the application exposes no direct PDF download route.
