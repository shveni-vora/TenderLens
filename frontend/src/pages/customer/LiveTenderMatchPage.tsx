import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { deadlineLabel, safeSourceLink, TenderMatchEvidence } from "@/components/TenderMatchEvidence";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/context/AuthContext";
import { api, type TenderMatch } from "@/lib/api";
import { requestError } from "@/lib/useWorkspaceRequest";

export function LiveTenderMatchPage({ id }: { id: string }) {
  const { authorized } = useAuth();
  const [data, setData] = useState<(TenderMatch & { profile_required: boolean }) | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saveResult, setSaveResult] = useState<{ id: string; saved: boolean; error?: string; pending?: boolean }>();

  async function saveTender() {
    setSaveResult({ id, saved: false, pending: true });
    try {
      await authorized((token) => api.saveShortlist(token, id));
      setSaveResult({ id, saved: true });
    } catch (failure) { setSaveResult({ id, saved: false, error: requestError(failure) }); }
  }

  useEffect(() => {
    const controller = new AbortController();
    void authorized((token) => api.tenderMatch(token, id, controller.signal))
      .then((result) => { if (!controller.signal.aborted) setData(result); })
      .catch((err: unknown) => {
        if (!controller.signal.aborted) setError(err instanceof Error ? err.message : "Could not load tender details.");
      });
    return () => controller.abort();
  }, [authorized, id]);

  const tender = data?.tender;
  const source = safeSourceLink(tender?.source_url ?? null);
  return (
    <AppShell mode="customer" title="Tender Details" subtitle={tender?.external_id}>
      <div className="space-y-5">
        <Link to="/tenders" className="text-sm font-medium underline">Discover tenders</Link>
        {error && <ErrorState message={error} />}
        {!error && !tender && <p role="status">Loading tender match…</p>}
        {tender && data && (
          <>
            <Card>
              <CardHeader><CardTitle>{tender.title || tender.external_id}</CardTitle></CardHeader>
              <CardContent className="space-y-2 text-sm">
                {saveResult?.id === id && saveResult.saved ? <Link to="/shortlisted" className="underline">Saved to shortlist</Link>
                  : <Button size="sm" variant="outline" disabled={saveResult?.id === id && saveResult.pending}
                    onClick={() => void saveTender()}>Save to shortlist</Button>}
                {saveResult?.id === id && saveResult.error && <ErrorState message={saveResult.error} />}
                {tender.issuing_organization && <p>{tender.issuing_organization}</p>}
                {tender.location && <p>{tender.location}</p>}
                {tender.estimated_value_inr && <p>Estimated tender value INR {tender.estimated_value_inr}</p>}
                <p>{deadlineLabel(tender)}</p>
                {!tender.active && <p className="text-amber-800 dark:text-amber-300">Outside the active recommendation window</p>}
                {source && <a href={source} target="_blank" rel="noreferrer" className="underline">Official notice</a>}
                {tender.document_urls.some((url) => safeSourceLink(url)) && (
                  <ul className="space-y-1">
                    {tender.document_urls.map((url, index) => {
                      const href = safeSourceLink(url);
                      return href && <li key={url}><a href={href} target="_blank" rel="noreferrer" className="underline">
                        Original document {index + 1}
                      </a></li>;
                    })}
                  </ul>
                )}
              </CardContent>
            </Card>
            {data.match && <TenderMatchEvidence match={data.match} />}
            {!data.match && <p className="text-sm text-slate-500">
              {data.profile_required ? <>Create a <Link to="/profile" className="underline">business profile</Link> to see your match.</>
                : "Matching evidence is unavailable for this tender."}
            </p>}
          </>
        )}
      </div>
    </AppShell>
  );
}
