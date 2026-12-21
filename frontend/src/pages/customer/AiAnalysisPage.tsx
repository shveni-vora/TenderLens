import { useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DEMO_TENDERS } from "@/data/demoTenders";

export function AiAnalysisPage() {
  const [selectedId, setSelectedId] = useState(DEMO_TENDERS[0].id);
  const tender = DEMO_TENDERS.find((t) => t.id === selectedId) ?? DEMO_TENDERS[0];

  return (
    <AppShell
      mode="customer"
      title="AI Tender Analysis"
      subtitle="Extractive page-cited intelligence without black-box guessing"
    >
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <select
            aria-label="Select tender for analysis"
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="h-10 max-w-xl rounded-md border border-slate-300 bg-white px-3 text-sm dark:border-slate-700 dark:bg-slate-900"
          >
            {DEMO_TENDERS.map((t) => (
              <option key={t.id} value={t.id}>
                [{t.dataSource}] {t.title}
              </option>
            ))}
          </select>
          <Badge variant="demo">DEMO ANALYSIS</Badge>
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <Card className="dark:border-slate-800 dark:bg-slate-900">
            <CardHeader>
              <CardTitle>Key Extracted Takeaways</CardTitle>
              <CardDescription>{tender.externalId}</CardDescription>
            </CardHeader>
            <CardContent>
              <ul className="list-disc space-y-2 pl-5 text-sm text-slate-600 dark:text-slate-300">
                {tender.aiSummaryPoints.map((pt) => <li key={pt}>{pt}</li>)}
              </ul>
            </CardContent>
          </Card>

          <Card className="dark:border-slate-800 dark:bg-slate-900">
            <CardHeader>
              <CardTitle>Eligibility Fit: {tender.businessEligibilityAnalysis.overallFit}</CardTitle>
              <CardDescription>Match Score: {tender.matchScore}%</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              <div>
                <p className="font-medium text-teal-700 dark:text-teal-400">Satisfied</p>
                <ul className="list-disc pl-5">
                  {tender.businessEligibilityAnalysis.matchedCriteria.map((c) => <li key={c}>{c}</li>)}
                </ul>
              </div>
              <div>
                <p className="font-medium text-amber-700 dark:text-amber-400">Action Items</p>
                <ul className="list-disc pl-5">
                  {tender.businessEligibilityAnalysis.gapsOrWarnings.map((g) => <li key={g}>{g}</li>)}
                </ul>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
