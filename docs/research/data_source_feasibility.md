# Data Source Feasibility Assessment — Indian Government Tender Portals

**Research Date**: 2026-12-18  
**Prepared For**: TenderLens  
**Compliance Note**: All feasibility checks used single, non-disruptive HTTP GET requests with a transparent User-Agent (`TenderLens-FeasibilityCheck/1.0`). No CAPTCHAs, login gates, or rate limits were bypassed.

---

## 1. Feasibility Classification Summary

| Portal | Official URL(s) | Classification | Primary Reason |
| :--- | :--- | :--- | :--- |
| **GeM (Government e-Marketplace)** | `https://gem.gov.in`, `https://bidplus.gem.gov.in/all-bids` | **Partially feasible** | Public bid listing page returns `200 OK` without CAPTCHA on initial load, but no open public REST API exists and internal XHR endpoints rely on session/CSRF tokens and WAF rate limits. |
| **CPPP (Central Public Procurement Portal)** | `https://eprocure.gov.in/eprocure/app` | **Manual import only** (or **Requires authorization** for XML/bulk) | GePNIC web interface enforces CAPTCHA on public search and document downloads (`captcha=True` observed in initial HTML); XML feeds are restricted to government ministries/CPSEs. |
| **Maharashtra e-Procurement** | `https://mahatenders.gov.in/nicgep/app` | **Manual import only** | Built on NIC GePNIC; mandates visual CAPTCHA verification before displaying search results or downloading NIT/BOQ files (`robots.txt` connection aborted). |
| **Gujarat e-Procurement (nProcure)** | `https://tender.nprocure.com`, `https://etender.gujarat.gov.in` | **Manual import only** | Session-bound CAPTCHA on public search, no public API, and missing intermediate SSL issuer chain in standard `certifi` bundle (`CERTIFICATE_VERIFY_FAILED`). |
| **Karnataka Public Procurement (KPPP)** | `https://kppp.karnataka.gov.in` | **Manual import only** | SPA shell (`9,948` bytes) with no open REST API; CAPTCHA and HTTP 403 anti-bot protections on search/download flows. |
| **Rajasthan SPPP (Transparency Portal)** | `https://sppp.rajasthan.gov.in` | **Partially feasible** | Server-rendered public transparency portal (`200 OK`, `112,582` bytes) under RTPP Act 2012; no open developer API, but public notices are accessible without login. |
| **Other State NIC Portals (e.g., TN, UP)** | `https://tntenders.gov.in`, `https://etender.up.nic.in` | **Manual import only** | Share the same NIC GePNIC architecture as CPPP/Maharashtra with CAPTCHA-gated search and downloads. |
| **Open Government Data (`data.gov.in`)** | `https://data.gov.in` | **Currently unavailable** (for live tenders) | Hosts periodic archival datasets only; does not provide real-time or daily live tender feeds for GeM/CPPP/states. |

---

## 2. Detailed Portal-by-Portal Findings

### 2.1 Government e-Marketplace (GeM)
- **Official URLs**: `https://gem.gov.in`, `https://bidplus.gem.gov.in/all-bids`
- **Public APIs / Datasets**: No open public REST API for anonymous bulk tender extraction. Enterprise/government APIs are restricted to authorized integrations.
- **Public Search**: Publicly searchable active bids, custom/BoQ bids, and past contract awards without login.
- **HTML & Dynamic Content**: `bidplus.gem.gov.in/all-bids` returned `HTTP 200` (`136,560` bytes, `captcha=False`). Uses dynamic JS/XHR rendering with session cookies and anti-CSRF tokens.
- **Metadata & PDFs**: Bid number, title, department, quantity, start/end dates, and downloadable bid PDFs/ATCs.
- **Pagination**: Client-side/XHR pagination on the bid listing page.
- **Auth & CAPTCHA**: No login or CAPTCHA on initial public `/all-bids` HTML; WAF rate limiting applies to automated requests.
- **Access Policies**: `bidplus.gem.gov.in/robots.txt` returned `HTTP 502` on check; GeM GTC restricts unauthorized automated harvesting or server overload.
- **Update Frequency**: Continuous / real-time as buyers publish bids.
- **Feasibility**: **Partially feasible** — suitable for low-rate, respectful public-page monitoring or manual/assisted export, not bulk unthrottled scraping.

### 2.2 Central Public Procurement Portal (CPPP)
- **Official URLs**: `https://eprocure.gov.in/eprocure/app`
- **Public APIs / Datasets**: No open developer REST API. XML data transfer is restricted to government departments/CPSEs.
- **Public Search**: Active tenders, by Organisation, Location, Closing Date, Classification, Corrigendum, and Bid Awards.
- **HTML & Dynamic Content**: `eprocure.gov.in/eprocure/app` returned `HTTP 200` (`46,133` bytes, `captcha=True`). Server-rendered Tapestry/GePNIC HTML.
- **Metadata & PDFs**: Tender ID, title, department, EMD, tender value, dates, NIT PDFs, and `.xls` BOQs.
- **Pagination**: Server-side stateful pagination tied to Tapestry session tokens.
- **Auth & CAPTCHA**: Public browsing requires no login, but CAPTCHA is enforced on search queries and document downloads; Class-3 DSC required for bidding.
- **Access Policies**: `robots.txt` returned `HTTP 404`; NIC security framework and portal terms prohibit bypassing CAPTCHAs or automated mass scraping.
- **Update Frequency**: Daily / continuous.
- **Feasibility**: **Manual import only** (compliant) unless official XML/API authorization is granted.

### 2.3 Maharashtra e-Procurement Portal
- **Official URL**: `https://mahatenders.gov.in/nicgep/app`
- **Public APIs / Datasets**: None publicly available.
- **Public Search & HTML**: Built on NIC GePNIC; homepage returned `HTTP 200` (`robots.txt` check aborted with `[WinError 10053]`).
- **Metadata & PDFs**: Tender ID, department, district, form of works, dates, NIT PDFs, and BOQ `.xls` files.
- **Auth & CAPTCHA**: Visual alphanumeric CAPTCHA required before displaying search results or downloading documents; Class-3 DSC for bidding.
- **Update Frequency**: Daily.
- **Feasibility**: **Manual import only** due to mandatory CAPTCHA on search and document downloads.

### 2.4 Gujarat e-Procurement Portal (nProcure)
- **Official URLs**: `https://tender.nprocure.com`, `https://etender.gujarat.gov.in`
- **Public APIs / Datasets**: None publicly available.
- **Public Search & HTML**: ASP.NET web application with internal AJAX/POST endpoints bound to `ASP.NET_SessionId` and anti-CSRF tokens. Probe returned `SSL: CERTIFICATE_VERIFY_FAILED` in standard Python `certifi`.
- **Auth & CAPTCHA**: Session-bound CAPTCHA on public tender search.
- **Feasibility**: **Manual import only** due to CAPTCHA and session-binding restrictions.

### 2.5 Karnataka Public Procurement Portal (KPPP)
- **Official URL**: `https://kppp.karnataka.gov.in`
- **Public APIs / Datasets**: None publicly available (official **KPPP Mobile** app exists for human users).
- **HTML & Dynamic Content**: Returned `HTTP 200` (`9,948` bytes) — lightweight SPA shell loading data dynamically.
- **Auth & CAPTCHA**: Visual CAPTCHA and HTTP 403 anti-bot mitigations on search/auth endpoints.
- **Feasibility**: **Manual import only**.

### 2.6 Rajasthan State Public Procurement Portal (SPPP)
- **Official URL**: `https://sppp.rajasthan.gov.in`
- **Public APIs / Datasets**: No open public REST API; enterprise integrations route through RISL/DoIT&C with departmental clearance.
- **HTML & Dynamic Content**: Returned `HTTP 200` (`112,582` bytes) — server-rendered public transparency portal under the RTPP Act 2012.
- **Metadata & PDFs**: Unique Bid Number (UBN), NIB notices, corrigenda, and award details.
- **Feasibility**: **Partially feasible** for respectful, low-frequency public notice inspection; requires explicit compliance review before scheduling.

---

## 3. Sources

- Live HTTP/robots.txt probes executed `2026-12-18` via `httpx` (`TenderLens-FeasibilityCheck/1.0`).
- Portal & Policy References: [gem.gov.in](https://gem.gov.in), [eprocure.gov.in](https://eprocure.gov.in), [gepnic.gov.in](https://gepnic.gov.in), [mahatenders.gov.in](https://mahatenders.gov.in), [tender.nprocure.com](https://tender.nprocure.com), [kppp.karnataka.gov.in](https://kppp.karnataka.gov.in), [sppp.rajasthan.gov.in](https://sppp.rajasthan.gov.in), [data.gov.in](https://data.gov.in) (accessed 2026-12-18).
