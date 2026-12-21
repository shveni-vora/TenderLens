import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { DEMO_TENDERS } from "@/data/demoTenders";

export function AdminTendersPage() {
  return (
    <AppShell mode="admin" title="Tender Management" subtitle="Inspect, label, and govern ingested tender records">
      <Card className="dark:border-slate-800 dark:bg-slate-900">
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>Tender Registry</CardTitle>
          <Badge variant="demo">DEMO RECORDS</Badge>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 text-xs text-slate-500 dark:border-slate-800">
              <tr>
                <th className="py-2 pr-4">External ID</th>
                <th className="py-2 pr-4">Title</th>
                <th className="py-2 pr-4">Source</th>
                <th className="py-2 pr-4">Deadline</th>
                <th className="py-2">Label</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {DEMO_TENDERS.map((t) => (
                <tr key={t.id}>
                  <td className="py-3 pr-4 font-mono text-xs">{t.externalId}</td>
                  <td className="py-3 pr-4 font-medium">{t.title}</td>
                  <td className="py-3 pr-4">{t.dataSource}</td>
                  <td className="py-3 pr-4">{t.submissionDeadline}</td>
                  <td className="py-3"><Badge variant="demo">DEMO</Badge></td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </AppShell>
  );
}
