import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { DEMO_TENDERS } from "@/data/demoTenders";

export function AdminValidationPage() {
  const fields = DEMO_TENDERS.flatMap((t) =>
    t.evidence.map((e) => ({ ...e, tenderId: t.externalId }))
  );

  return (
    <AppShell mode="admin" title="Extraction Validation" subtitle="Review conflicting or low-confidence extracted fields">
      <Card className="dark:border-slate-800 dark:bg-slate-900">
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>Extracted Fields Audit</CardTitle>
          <Badge variant="demo">DEMO</Badge>
        </CardHeader>
        <CardContent className="space-y-3">
          {fields.map((f, idx) => (
            <div key={idx} className="rounded-lg border border-slate-200 p-3 text-sm dark:border-slate-800">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold">{f.tenderId} — {f.field}: {f.value}</span>
                <Badge variant={f.status === "conflicting" ? "amber" : "teal"}>{f.status}</Badge>
              </div>
              <p className="mt-1 text-xs text-slate-500">{f.documentRef} · Page {f.pageNumber}</p>
            </div>
          ))}
        </CardContent>
      </Card>
    </AppShell>
  );
}
