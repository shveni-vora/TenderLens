import { ArrowLeft, Bookmark, BookmarkCheck, ExternalLink, FileText } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { DEMO_TENDERS } from "@/data/demoTenders";
import { useShortlist } from "@/lib/useShortlist";
import { LiveTenderMatchPage } from "@/pages/customer/LiveTenderMatchPage";

export function TenderDetailsPage() {
  const { id } = useParams();
  const { shortlistedIds, toggleShortlist } = useShortlist();
  const tender = DEMO_TENDERS.find((t) => t.id === id);

  if (id && /^[0-9a-f]{24}$/i.test(id)) return <LiveTenderMatchPage key={id} id={id} />;

  if (!tender) {
    return (
      <AppShell mode="customer" title="Tender Details">
        <ErrorState message="Tender record could not be found." />
      </AppShell>
    );
  }

  const isShortlisted = shortlistedIds.includes(tender.id);

  return (
    <AppShell mode="customer" title="Tender Details" subtitle={tender.externalId}>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link to="/tenders" className="inline-flex items-center gap-1.5 text-sm text-slate-600 hover:text-teal-700 dark:text-slate-300">
            <ArrowLeft className="h-4 w-4" /> Back to Discover Tenders
          </Link>
          <div className="flex items-center gap-2">
            {tender.isDemo && <Badge variant="demo">DEMO RECORD</Badge>}
            <Button
              variant={isShortlisted ? "default" : "outline"}
              size="sm"
              onClick={() => toggleShortlist(tender.id)}
            >
              {isShortlisted ? <BookmarkCheck className="h-4 w-4" /> : <Bookmark className="h-4 w-4" />}
              {isShortlisted ? "Shortlisted" : "Shortlist"}
            </Button>
          </div>
        </div>

        {/* 1. Tender Overview */}
        <Card className="dark:border-slate-800 dark:bg-slate-900">
          <CardHeader>
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="navy">{tender.dataSource}</Badge>
              <Badge variant="teal">{tender.category}</Badge>
              <span className="text-xs text-slate-500">{tender.location}</span>
            </div>
            <CardTitle className="pt-1 text-xl">{tender.title}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm text-slate-600 dark:text-slate-300">
            <p><strong>Issuing Organization:</strong> {tender.issuingOrganization}</p>
            <p>{tender.shortSummary}</p>
          </CardContent>
        </Card>

        <div className="grid gap-6 lg:grid-cols-2">
          {/* 2. Financial Information */}
          <Card className="dark:border-slate-800 dark:bg-slate-900">
            <CardHeader><CardTitle>Financial Information</CardTitle></CardHeader>
            <CardContent className="space-y-2 text-sm">
              <p><strong>Estimated Value:</strong> {tender.estimatedValueInr}</p>
              <p><strong>EMD Amount:</strong> {tender.emdAmountInr}</p>
            </CardContent>
          </Card>

          {/* 5. Important Dates */}
          <Card className="dark:border-slate-800 dark:bg-slate-900">
            <CardHeader><CardTitle>Important Dates</CardTitle></CardHeader>
            <CardContent className="space-y-2 text-sm">
              {tender.importantDates.map((d) => (
                <div key={d.label} className="flex justify-between border-b border-slate-100 pb-1 last:border-0 dark:border-slate-800">
                  <span className="text-slate-500">{d.label}</span>
                  <span className="font-medium">{d.date}</span>
                </div>
              ))}
            </CardContent>
          </Card>

          {/* 3. Eligibility Criteria */}
          <Card className="dark:border-slate-800 dark:bg-slate-900">
            <CardHeader><CardTitle>Eligibility Criteria</CardTitle></CardHeader>
            <CardContent>
              <ul className="list-disc space-y-1.5 pl-5 text-sm text-slate-600 dark:text-slate-300">
                {tender.eligibilityCriteria.map((item) => <li key={item}>{item}</li>)}
              </ul>
            </CardContent>
          </Card>

          {/* 4. Technical Requirements */}
          <Card className="dark:border-slate-800 dark:bg-slate-900">
            <CardHeader><CardTitle>Technical Requirements</CardTitle></CardHeader>
            <CardContent>
              <ul className="list-disc space-y-1.5 pl-5 text-sm text-slate-600 dark:text-slate-300">
                {tender.technicalRequirements.map((item) => <li key={item}>{item}</li>)}
              </ul>
            </CardContent>
          </Card>

          {/* 6. Payment Terms */}
          <Card className="dark:border-slate-800 dark:bg-slate-900">
            <CardHeader><CardTitle>Payment Terms</CardTitle></CardHeader>
            <CardContent className="text-sm text-slate-600 dark:text-slate-300">
              {tender.paymentTerms}
            </CardContent>
          </Card>

          {/* 7. AI Summary */}
          <Card className="dark:border-slate-800 dark:bg-slate-900">
            <CardHeader><CardTitle>AI Summary</CardTitle></CardHeader>
            <CardContent>
              <ul className="list-disc space-y-1.5 pl-5 text-sm text-slate-600 dark:text-slate-300">
                {tender.aiSummaryPoints.map((pt) => <li key={pt}>{pt}</li>)}
              </ul>
            </CardContent>
          </Card>
        </div>

        {/* 8. Business Eligibility Analysis */}
        <Card className="dark:border-slate-800 dark:bg-slate-900">
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Business Eligibility Analysis</CardTitle>
            <Badge variant="teal">{tender.businessEligibilityAnalysis.overallFit}</Badge>
          </CardHeader>
          <CardContent className="grid gap-4 md:grid-cols-2 text-sm">
            <div>
              <h4 className="mb-2 font-semibold text-teal-700 dark:text-teal-400">Matched Criteria</h4>
              <ul className="list-disc space-y-1 pl-5">
                {tender.businessEligibilityAnalysis.matchedCriteria.map((m) => <li key={m}>{m}</li>)}
              </ul>
            </div>
            <div>
              <h4 className="mb-2 font-semibold text-amber-700 dark:text-amber-400">Gaps / Verification Needed</h4>
              <ul className="list-disc space-y-1 pl-5">
                {tender.businessEligibilityAnalysis.gapsOrWarnings.map((g) => <li key={g}>{g}</li>)}
              </ul>
            </div>
          </CardContent>
        </Card>

        {/* 9. Original Documents */}
        <Card className="dark:border-slate-800 dark:bg-slate-900">
          <CardHeader><CardTitle>Original Documents</CardTitle></CardHeader>
          <CardContent className="space-y-2">
            {tender.documents.map((doc) => (
              <div key={doc.name} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-sm dark:border-slate-800">
                <span className="flex items-center gap-2 font-medium">
                  <FileText className="h-4 w-4 text-teal-600" />
                  {doc.name}
                </span>
                <span className="text-xs text-slate-500">{doc.type} · {doc.pages} pages · {doc.size}</span>
              </div>
            ))}
            <a
              href={tender.sourceUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 pt-2 text-xs font-medium text-teal-700 hover:underline dark:text-teal-400"
            >
              Official Source Portal <ExternalLink className="h-3.5 w-3.5" />
            </a>
          </CardContent>
        </Card>

        {/* 10. Source Evidence */}
        <Card className="dark:border-slate-800 dark:bg-slate-900">
          <CardHeader><CardTitle>Source Evidence (Page-Level Citations)</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            {tender.evidence.map((ev) => (
              <div key={`${ev.field}-${ev.pageNumber}`} className="rounded-lg border border-slate-200 p-3 text-sm dark:border-slate-800">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold">{ev.field}: {ev.value}</span>
                  <div className="flex items-center gap-2">
                    <Badge variant={ev.status === "conflicting" ? "amber" : "teal"}>
                      {ev.status}
                    </Badge>
                    <span className="text-xs text-slate-500">
                      {ev.documentRef} · Page {ev.pageNumber}
                    </span>
                  </div>
                </div>
                <p className="mt-1.5 text-xs italic text-slate-600 dark:text-slate-400">
                  “{ev.snippet}”
                </p>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
