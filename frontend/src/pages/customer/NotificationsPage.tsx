import { useCallback, useState } from "react";
import { Link } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { Pagination, timeLabel } from "@/components/WorkspaceControls";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/lib/api";
import { requestError, useWorkspaceRequest } from "@/lib/useWorkspaceRequest";

export function NotificationsPage() {
  const { authorized } = useAuth();
  const [page, setPage] = useState(1);
  const [unread, setUnread] = useState(false);
  const [marking, setMarking] = useState("");
  const [mutationError, setMutationError] = useState("");
  const load = useCallback((token: string, signal: AbortSignal) => api.notifications(token, page, unread, signal), [page, unread]);
  const { data, error, pending, refresh } = useWorkspaceRequest(load);

  async function mark(id: string) {
    setMarking(id);
    setMutationError("");
    try { await authorized((token) => api.readNotification(token, id)); refresh(); }
    catch (failure) { setMutationError(requestError(failure)); }
    finally { setMarking(""); }
  }

  return <AppShell mode="customer" title="Notifications" subtitle="Tender matches, deadlines and changes to saved notices.">
    <div className="space-y-4">
      <div className="flex flex-wrap gap-4 text-sm">
        <label><input className="mr-2" type="checkbox" checked={unread} onChange={(event) => {
          setUnread(event.target.checked); setPage(1);
        }} />Unread only</label>
        {data && <span>{data.unread} unread</span>}
        <Link className="underline" to="/deadlines">Notification settings</Link>
      </div>
      {pending && <p role="status">Loading notifications…</p>}
      {(error || mutationError) && <ErrorState message={error || mutationError} />}
      {data && !data.items.length && <p>No notifications on this page.</p>}
      {data?.items.map((item) => <Card key={item.id}>
        <CardHeader><CardTitle className="text-base">{item.title}{!item.is_read && " · Unread"}</CardTitle></CardHeader>
        <CardContent className="space-y-2 text-sm">
          <p>{item.body}</p><p>{timeLabel(item.created_at)} IST</p>
          <div className="flex flex-wrap items-center gap-3">
            {item.tender_id && <Link className="underline" to={"/tenders/" + item.tender_id}>View tender</Link>}
            {!item.is_read && <Button variant="outline" size="sm" disabled={!!marking} onClick={() => void mark(item.id)}>Mark as read</Button>}
          </div>
        </CardContent>
      </Card>)}
      {data && <Pagination page={data.page} limit={data.limit} total={data.total} change={setPage} pending={pending} />}
    </div>
  </AppShell>;
}
