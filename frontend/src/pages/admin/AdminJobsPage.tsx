import { useCallback, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Pagination, timeLabel } from "@/components/WorkspaceControls";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { api } from "@/lib/api";
import { useWorkspaceRequest } from "@/lib/useWorkspaceRequest";

export function AdminJobsPage() {
  const [page, setPage] = useState(1);
  const load = useCallback((token: string, signal: AbortSignal) => api.automationRuns(token, page, signal), [page]);
  const { data, error, pending, refresh } = useWorkspaceRequest(load);
  return <AppShell mode="admin" title="Scheduled jobs" subtitle="Execution history for collection, processing, recommendations and reminders.">
    <div className="space-y-4">
      <Button variant="outline" size="sm" onClick={refresh}>Refresh runs</Button>
      {pending && <p role="status">Loading executions…</p>}
      {error && <ErrorState message={error} />}
      {data && !data.items.length && <p>The automation worker has recorded no runs.</p>}
      {data?.items.map((run) => <Card key={run.id}>
        <CardHeader><CardTitle className="text-base capitalize">{run.job} · {run.status}</CardTitle></CardHeader>
        <CardContent className="space-y-1 text-sm">
          <p>Started {timeLabel(run.started_at)} IST</p>
          {run.finished_at && <p>Finished {timeLabel(run.finished_at)} IST</p>}
          {run.error && <p>Failure type {run.error}</p>}
          {run.counts && <dl className="grid gap-2 sm:grid-cols-3">{Object.entries(run.counts).map(([name, count]) =>
            <div key={name}><dt>{name.replaceAll("_", " ")}</dt><dd>{count}</dd></div>)}</dl>}
        </CardContent>
      </Card>)}
      {data && <Pagination page={data.page} limit={data.limit} total={data.total} change={setPage} pending={pending} />}
    </div>
  </AppShell>;
}
