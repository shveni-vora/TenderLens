import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { DEMO_ADMIN_SOURCES } from "@/data/demoTenders";

export function AdminSourcesPage() {
  return (
    <AppShell mode="admin" title="Data-Source Management" subtitle="Compliance classifications & connector status">
      <Card className="dark:border-slate-800 dark:bg-slate-900">
        <CardHeader>
          <CardTitle>Procurement Portal Registry</CardTitle>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 text-xs text-slate-500 dark:border-slate-800">
              <tr>
                <th className="py-2 pr-4">Portal</th>
                <th className="py-2 pr-4">Feasibility Classification</th>
                <th className="py-2 pr-4">Mode</th>
                <th className="py-2">Last Run</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {DEMO_ADMIN_SOURCES.map((s) => (
                <tr key={s.code}>
                  <td className="py-3 pr-4 font-medium">{s.name}</td>
                  <td className="py-3 pr-4">
                    <Badge variant={s.classification === "Partially feasible" ? "teal" : "amber"}>
                      {s.classification}
                    </Badge>
                  </td>
                  <td className="py-3 pr-4">{s.status}</td>
                  <td className="py-3 text-xs text-slate-500">{s.lastRun}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </AppShell>
  );
}
