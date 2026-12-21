import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

const DEMO_LOGS = [
  { ts: "2026-12-18T15:50:00Z", level: "INFO", msg: "MongoDB indexes verified across 14 collections." },
  { ts: "2026-12-18T15:52:10Z", level: "WARNING", msg: "CPPP public search returned CAPTCHA; connector aborted per policy." },
];

export function AdminLogsPage() {
  return (
    <AppShell mode="admin" title="System Logs" subtitle="Structured application & pipeline logs">
      <Card className="dark:border-slate-800 dark:bg-slate-900">
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>Recent Log Events</CardTitle>
          <Badge variant="demo">DEMO</Badge>
        </CardHeader>
        <CardContent className="space-y-2 font-mono text-xs">
          {DEMO_LOGS.map((l, i) => (
            <div key={i} className="rounded-md bg-slate-100 p-2.5 dark:bg-slate-800">
              <span className="text-slate-500">{l.ts}</span>{" "}
              <span className="font-bold text-teal-700 dark:text-teal-400">[{l.level}]</span>{" "}
              <span>{l.msg}</span>
            </div>
          ))}
        </CardContent>
      </Card>
    </AppShell>
  );
}
