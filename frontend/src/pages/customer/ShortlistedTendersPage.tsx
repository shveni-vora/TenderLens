import { useCallback, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { safeSourceLink } from "@/components/TenderMatchEvidence";
import { dateLabel, fieldStyle, milestoneLabel, milestoneNames, Pagination, timeLabel } from "@/components/WorkspaceControls";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/lib/api";
import { requestError, useWorkspaceRequest } from "@/lib/useWorkspaceRequest";
import type { SavedTender, TrackingStatus } from "@/lib/workspaceTypes";

function Versions({ id }: { id: string }) {
  const [page, setPage] = useState(1);
  const load = useCallback((token: string, signal: AbortSignal) => api.shortlistVersions(token, id, page, signal), [id, page]);
  const { data, error, pending } = useWorkspaceRequest(load);
  return <section className="space-y-2 text-sm" aria-label="Tender modifications">
    {pending && <p role="status">Loading tender versions…</p>}
    {error && <ErrorState message={error} />}
    {data?.items.map((version) => <div key={version.id} className="rounded border p-2">
      <p>Version {version.number} · {timeLabel(version.created_at)} IST</p>
      <p>{version.number === 1 ? "Initial publication" : version.changed_fields.map((name) => name.replaceAll("_", " ")).join(", ")}</p>
      {version.submission_deadline && <p>Submission deadline · {version.deadline_precision === "date_only"
        ? dateLabel(version.submission_deadline) + " · time unverified" : timeLabel(version.submission_deadline) + " IST"}</p>}
      {version.source_url && safeSourceLink(version.source_url) && <a className="underline" href={version.source_url} target="_blank" rel="noreferrer">Source notice</a>}
      {version.corrigendum_urls.filter(safeSourceLink).map((url, i) => <p key={url}>
        <a className="underline" href={url} target="_blank" rel="noreferrer">Corrigendum {i + 1}</a>
      </p>)}
    </div>)}
    {data && <Pagination page={data.page} limit={data.limit} total={data.total} change={setPage} pending={pending} />}
  </section>;
}

function SavedCard({ item, refresh }: { item: SavedTender; refresh: () => void }) {
  const { authorized } = useAuth();
  const [error, setError] = useState("");
  const [working, setWorking] = useState(false);
  const [history, setHistory] = useState(false);
  const id = item.tender.id;
  const title = item.tender.title || item.tender.external_id;

  async function mutate(action: (token: string) => Promise<unknown>) {
    setError("");
    setWorking(true);
    try { await authorized(action); refresh(); }
    catch (failure) { setError(requestError(failure)); }
    finally { setWorking(false); }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    void mutate((token) => api.editShortlist(token, id, {
      notes: String(values.get("notes")), tracking_status: values.get("tracking") as TrackingStatus,
    }));
  }

  return <Card>
    <CardHeader><CardTitle className="text-base"><Link className="underline" to={"/tenders/" + id}>{title}</Link></CardTitle></CardHeader>
    <CardContent className="space-y-3">
      <p className="text-sm">Source status · {item.tender_status || "Unverified"}</p>
      {item.modified && <p className="text-sm font-medium">Tender has changed since last review</p>}
      {item.events.map((event) => <p className="text-sm" key={event.kind}>{milestoneNames[event.kind]} · {milestoneLabel(event)}</p>)}
      {!item.events.some((event) => event.kind === "submission") && <p className="text-sm">Submission deadline unverified</p>}
      <form onSubmit={submit} className="space-y-2">
        <label className="block text-sm">Tracking status
          <select name="tracking" className={fieldStyle} defaultValue={item.tracking_status}>
            {["saved", "reviewing", "preparing", "submitted", "passed"].map((status) => <option key={status}>{status}</option>)}
          </select>
        </label>
        <label className="block text-sm">Personal notes
          <textarea className={fieldStyle} name="notes" maxLength={2000} defaultValue={item.notes} />
        </label>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" type="submit" disabled={working}>Save changes</Button>
          <Button size="sm" variant="outline" type="button" onClick={() => setHistory(!history)} aria-expanded={history}>Tender modifications</Button>
          {history && item.modified && <Button size="sm" variant="outline" type="button" disabled={working}
            onClick={() => void mutate((token) => api.editShortlist(token, id, { mark_seen: true }))}>Mark modifications reviewed</Button>}
          <Button size="sm" variant="outline" type="button" disabled={working} onClick={() => void mutate((token) => api.removeShortlist(token, id))}>Remove tender</Button>
        </div>
      </form>
      {error && <ErrorState message={error} />}
      {history && <Versions id={id} />}
    </CardContent>
  </Card>;
}

export function ShortlistedTendersPage() {
  const [page, setPage] = useState(1);
  const load = useCallback((token: string, signal: AbortSignal) => api.shortlists(token, page, signal), [page]);
  const { data, error, pending, refresh } = useWorkspaceRequest(load);
  return <AppShell mode="customer" title="Shortlisted Tenders" subtitle="Track saved notices, personal notes and modifications.">
    <div className="space-y-4">
      {pending && <p role="status">Loading shortlist…</p>}
      {error && <ErrorState message={error} />}
      {data && !data.items.length && <p>No saved tenders on this page. <Link className="underline" to="/tenders">Discover tenders</Link></p>}
      {data?.items.map((item) => <SavedCard key={item.tender.id} item={item} refresh={refresh} />)}
      {data && <Pagination page={data.page} limit={data.limit} total={data.total} change={setPage} pending={pending} />}
    </div>
  </AppShell>;
}
