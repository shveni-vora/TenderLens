/**
 * Clearly labeled DEMO / SAMPLE fixtures used ONLY where backend APIs are not yet implemented.
 * Never represent these records as live government tender data.
 */

export interface EvidenceRef {
  field: string;
  value: string;
  documentRef: string;
  pageNumber: number;
  snippet: string;
  status: "verified" | "conflicting" | "missing";
}

export interface DemoTender {
  id: string;
  isDemo: true;
  externalId: string;
  title: string;
  issuingOrganization: string;
  category: string;
  location: string;
  state: string;
  estimatedValueInr: string;
  emdAmountInr: string;
  submissionDeadline: string;
  remainingDays: number;
  matchScore?: number;
  shortSummary: string;
  dataSource: "GeM" | "CPPP" | "Mahatenders" | "nProcure" | "KPPP";
  sourceUrl: string;
  paymentTerms: string;
  eligibilityCriteria: string[];
  technicalRequirements: string[];
  importantDates: { label: string; date: string }[];
  aiSummaryPoints: string[];
  businessEligibilityAnalysis: {
    overallFit: "Strong Fit" | "Partial Fit" | "Needs Review";
    matchedCriteria: string[];
    gapsOrWarnings: string[];
  };
  documents: { name: string; pages: number; size: string; type: string }[];
  evidence: EvidenceRef[];
}

export const DEMO_TENDERS: DemoTender[] = [
  {
    id: "demo-gem-2026-001",
    isDemo: true,
    externalId: "GEM/2026/B/5041298",
    title: "Supply & Installation of Solar Street Lighting Systems (LED 60W)",
    issuingOrganization: "Rural Development Department, Maharashtra",
    category: "Renewable Energy & Electrical",
    location: "Pune, Maharashtra",
    state: "Maharashtra",
    estimatedValueInr: "₹1,45,00,000",
    emdAmountInr: "₹2,90,000 (MSE Exempt)",
    submissionDeadline: "2027-01-08",
    remainingDays: 21,
    matchScore: 89,
    shortSummary:
      "Turnkey supply, installation, and 5-year AMC of 450 MNRE-compliant solar LED street light poles across Pune district.",
    dataSource: "GeM",
    sourceUrl: "https://bidplus.gem.gov.in/all-bids",
    paymentTerms: "70% on delivery & inspection, 20% post-commissioning, 10% after 90-day performance run.",
    eligibilityCriteria: [
      "Minimum average annual turnover of ₹75 Lakhs in the last 3 financial years.",
      "MSE bidders with valid Udyam Registration are exempt from EMD.",
      "ISO 9001:2015 and MNRE/BIS test certification for solar luminaires.",
    ],
    technicalRequirements: [
      "60W LED luminaire with minimum 135 lm/W efficacy and IP66 ingress protection.",
      "LiFePO4 battery bank 12.8V 30Ah with 3-day autonomy.",
      "6-meter hot-dip galvanized octagonal pole.",
    ],
    importantDates: [
      { label: "Published Date", date: "2026-12-12" },
      { label: "Pre-Bid Clarification", date: "2026-12-23" },
      { label: "Submission Deadline", date: "2027-01-08 15:00 IST" },
      { label: "Technical Bid Opening", date: "2027-01-08 15:30 IST" },
    ],
    aiSummaryPoints: [
      "High MSE suitability: EMD exemption applies via Udyam Registration (Page 4).",
      "Requires valid BIS/MNRE luminaire test report dated within 24 months (Page 11).",
      "Buyer ATC specifies 45-day delivery window from GeM contract award (Page 18).",
    ],
    businessEligibilityAnalysis: {
      overallFit: "Strong Fit",
      matchedCriteria: [
        "Matches Electrical & Solar product catalog",
        "Operating state includes Maharashtra",
        "Udyam MSE EMD exemption applicable",
      ],
      gapsOrWarnings: [
        "Verify MNRE/BIS test certificate validity before technical bid upload.",
      ],
    },
    documents: [
      { name: "GeM_Bid_5041298_NIT.pdf", pages: 24, size: "1.8 MB", type: "NIT + ATC" },
      { name: "Solar_Luminaire_Specs_BOQ.pdf", pages: 8, size: "620 KB", type: "Technical Specs" },
    ],
    evidence: [
      {
        field: "Estimated Tender Value",
        value: "₹1,45,00,000",
        documentRef: "GeM_Bid_5041298_NIT.pdf",
        pageNumber: 2,
        snippet: "Estimated Bid Value: INR 1,45,00,000 (inclusive of GST and 5-year CMC).",
        status: "verified",
      },
      {
        field: "EMD Amount",
        value: "₹2,90,000 (MSE Exempt)",
        documentRef: "GeM_Bid_5041298_NIT.pdf",
        pageNumber: 4,
        snippet: "EMD Amount: Rs. 2,90,000. Micro and Small Enterprises (MSEs) are exempted upon Udyam upload.",
        status: "verified",
      },
      {
        field: "Turnover Requirement",
        value: "₹75,00,000 avg/yr",
        documentRef: "GeM_Bid_5041298_NIT.pdf",
        pageNumber: 7,
        snippet: "Minimum Average Annual Turnover of the bidder (for 3 years): 75 Lakh(s).",
        status: "verified",
      },
    ],
  },
  {
    id: "demo-cppp-2026-002",
    isDemo: true,
    externalId: "2026_NHAI_219844_1",
    title: "Annual Maintenance of Highway SCADA & CCTV Surveillance Network",
    issuingOrganization: "National Highways Authority of India (NHAI)",
    category: "IT, Networking & Security",
    location: "Ahmedabad–Vadodara Corridor, Gujarat",
    state: "Gujarat",
    estimatedValueInr: "₹92,40,000",
    emdAmountInr: "₹1,85,000",
    submissionDeadline: "2026-12-30",
    remainingDays: 12,
    matchScore: 76,
    shortSummary:
      "Preventive and corrective maintenance of IP CCTV cameras, fiber links, and control-room SCADA servers for 24 months.",
    dataSource: "CPPP",
    sourceUrl: "https://eprocure.gov.in/eprocure/app",
    paymentTerms: "Quarterly SLA-linked billing within 30 days of certified uptime report.",
    eligibilityCriteria: [
      "At least 3 years of experience in CCTV/IT infrastructure AMC for Govt/PSU.",
      "ISO 27001 or ISO 9001 certification.",
      "Local service engineer presence in Gujarat.",
    ],
    technicalRequirements: [
      "99.5% monthly camera & NVR uptime SLA.",
      "4-hour on-site response time for critical corridor nodes.",
    ],
    importantDates: [
      { label: "Published Date", date: "2026-12-08" },
      { label: "Submission Deadline", date: "2026-12-30 17:00 IST" },
      { label: "Technical Bid Opening", date: "2026-12-31 11:00 IST" },
    ],
    aiSummaryPoints: [
      "Corrigendum #1 extended submission deadline from Dec 24 to Dec 30 (Page 1).",
      "Strict 99.5% SLA penalty clause up to 10% of quarterly bill (Page 19).",
    ],
    businessEligibilityAnalysis: {
      overallFit: "Partial Fit",
      matchedCriteria: [
        "IT & Surveillance AMC matches service capabilities",
        "ISO 9001 certification satisfied",
      ],
      gapsOrWarnings: [
        "Confirm local Gujarat engineer deployment commitment letter.",
      ],
    },
    documents: [
      { name: "NHAI_SCADA_AMC_NIT.pdf", pages: 36, size: "2.4 MB", type: "NIT" },
      { name: "Corrigendum_1_Dates.pdf", pages: 2, size: "180 KB", type: "Corrigendum" },
    ],
    evidence: [
      {
        field: "Submission Deadline",
        value: "2026-12-30 17:00 IST",
        documentRef: "Corrigendum_1_Dates.pdf",
        pageNumber: 1,
        snippet: "Last date of online bid submission is hereby extended to 30-Dec-2026 05:00 PM.",
        status: "conflicting",
      },
      {
        field: "EMD Amount",
        value: "₹1,85,000",
        documentRef: "NHAI_SCADA_AMC_NIT.pdf",
        pageNumber: 5,
        snippet: "Bid Security / EMD of Rs. 1,85,000/- via BG or online e-payment.",
        status: "verified",
      },
    ],
  },
  {
    id: "demo-maha-2026-003",
    isDemo: true,
    externalId: "2026_PWD_MH_88412",
    title: "Construction of Modular Prefabricated Primary Health Sub-Centres (6 Units)",
    issuingOrganization: "Public Works Department, Government of Maharashtra",
    category: "Civil & Infrastructure Works",
    location: "Nashik & Palghar, Maharashtra",
    state: "Maharashtra",
    estimatedValueInr: "₹3,20,00,000",
    emdAmountInr: "₹3,20,000",
    submissionDeadline: "2027-01-15",
    remainingDays: 28,
    matchScore: 64,
    shortSummary:
      "Design, fabrication, and civil foundation works for 6 modular healthcare units with electrical and plumbing fit-outs.",
    dataSource: "Mahatenders",
    sourceUrl: "https://mahatenders.gov.in/nicgep/app",
    paymentTerms: "Stage-wise running bills against milestone completion certified by Executive Engineer.",
    eligibilityCriteria: [
      "PWD Class-IV or equivalent registered civil contractor.",
      "Completed at least one similar modular/prefab building worth ₹1.28 Cr in last 5 years.",
    ],
    technicalRequirements: [
      "PUF-insulated sandwich panels (60mm) with seismic zone-III structural compliance.",
    ],
    importantDates: [
      { label: "Published Date", date: "2026-12-14" },
      { label: "Submission Deadline", date: "2027-01-15 16:00 IST" },
    ],
    aiSummaryPoints: [
      "Requires valid Maharashtra PWD contractor registration (Page 3).",
      "Single similar-work completion certificate of ₹1.28 Cr mandatory (Page 9).",
    ],
    businessEligibilityAnalysis: {
      overallFit: "Needs Review",
      matchedCriteria: ["Maharashtra geography match"],
      gapsOrWarnings: [
        "PWD Class-IV registration and ₹1.28 Cr prior single-work credential required.",
      ],
    },
    documents: [
      { name: "PWD_Nashik_Modular_PHC_NIT.pdf", pages: 48, size: "3.1 MB", type: "NIT" },
    ],
    evidence: [
      {
        field: "Estimated Tender Value",
        value: "₹3,20,00,000",
        documentRef: "PWD_Nashik_Modular_PHC_NIT.pdf",
        pageNumber: 2,
        snippet: "Estimated cost put to tender: Rs. 3,20,00,000/-.",
        status: "verified",
      },
    ],
  },
];

export const DEMO_ADMIN_SOURCES = [
  { code: "gem", name: "GeM (bidplus.gem.gov.in)", classification: "Partially feasible", status: "Active (Polite)", lastRun: "2026-12-18 18:00 IST", records: 0 },
  { code: "cppp", name: "CPPP (eprocure.gov.in)", classification: "Manual import only", status: "Manual Upload", lastRun: "—", records: 0 },
  { code: "mahatenders", name: "Maharashtra (mahatenders.gov.in)", classification: "Manual import only", status: "Manual Upload", lastRun: "—", records: 0 },
  { code: "nprocure", name: "Gujarat (tender.nprocure.com)", classification: "Manual import only", status: "Manual Upload", lastRun: "—", records: 0 },
  { code: "kppp", name: "Karnataka (kppp.karnataka.gov.in)", classification: "Manual import only", status: "Manual Upload", lastRun: "—", records: 0 },
  { code: "sppp_rj", name: "Rajasthan SPPP (sppp.rajasthan.gov.in)", classification: "Partially feasible", status: "Paused (Review)", lastRun: "—", records: 0 },
];
