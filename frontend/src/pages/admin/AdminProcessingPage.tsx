import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { DEMO_TENDERS } from "@/data/demoTenders";

export function AdminProcessingPage() {
  return (
    <AppShell mode="admin" title="Document Processing" subtitle="PyMuPDF text extraction & page-density status">
      <Card className="dark:border-slate-800 dark:bg-slate-900">
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>Document Queue</CardTitle>
          <Badge variant="demo">DEMO</Badge>
        </CardHeader>
        <CardContent className="space-y-3">
          {DEMO_TENDERS.flatMap((t) =>
            t.documents.map((doc) => (
              <div key={doc.name} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 p-3 text-sm dark:border-slate-800">
                <div>
                  <p className="font-medium">{doc.name}</p>
                  <p className="text-xs text-slate-500">{t.externalId} · {doc.pages} pages · {doc.size}</p>
                </div>
                <Badge variant="teal">Parsed (Text PDF)</Badge>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </AppShell>
  );
}
