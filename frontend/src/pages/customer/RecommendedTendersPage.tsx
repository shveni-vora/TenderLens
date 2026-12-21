import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { deadlineLabel, EligibilityBadge, eligibilityLabels } from "@/components/TenderMatchEvidence";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { useAuth } from "@/context/AuthContext";
import { api, type MatchList } from "@/lib/api";

const selectStyle = "rounded-md border border-slate-300 bg-white px-3 py-2 dark:border-slate-700 dark:bg-slate-900";

export function RecommendedTendersPage() {
  const { authorized } = useAuth();
  const [minimum, setMinimum] = useState("0");
  const [eligibility, setEligibility] = useState("");
  const [archive, setArchive] = useState(false);
  const [data, setData] = useState<MatchList | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    const params = new URLSearchParams({ min_score: minimum, include_expired: String(archive) });
    if (eligibility) params.set("eligibility", eligibility);
    void authorized((token) => api.recommendations(token, params, controller.signal))
      .then((result) => { if (!controller.signal.aborted) setData(result); })
      .catch((err: unknown) => {
        if (!controller.signal.aborted) setError(err instanceof Error ? err.message : "Could not load recommendations.");
      })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [authorized, minimum, eligibility, archive]);

  return (
    <AppShell mode="customer" title="Recommended Tenders" subtitle="Relevance and mandatory eligibility are evaluated separately">
      <div className="space-y-5">
        <div className="flex flex-wrap items-end gap-4 text-sm">
          <label className="grid gap-1 font-medium">
            Minimum relevance
            <select className={selectStyle} value={minimum} onChange={(event) => setMinimum(event.target.value)}>
              <option value="0">Any score</option>
              {[25, 50, 75, 90].map((score) => <option key={score} value={score}>{score} or higher</option>)}
            </select>
          </label>
          <label className="grid gap-1 font-medium">
            Eligibility
            <select className={selectStyle} value={eligibility} onChange={(event) => setEligibility(event.target.value)}>
              <option value="">All statuses</option>
              {Object.entries(eligibilityLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
            </select>
          </label>
          <label className="mb-2 flex items-center gap-2">
            <input type="checkbox" checked={archive} onChange={(event) => setArchive(event.target.checked)} />
            Include expired or unverified deadlines
          </label>
        </div>
        {loading && <p role="status">Loading recommendations…</p>}
        {!loading && error && <ErrorState message={error} />}
        {!loading && !error && data?.profile_required && (
          <Card><CardContent className="pt-6 text-sm">
            Create a <Link to="/profile" className="font-medium underline">business profile</Link> to see recommendations.
          </CardContent></Card>
        )}
        {!loading && !error && data && !data.profile_required && (
          <>
            {data.candidate_window_limited && <p className="text-sm text-slate-500">
              Showing scores from the {data.candidate_count} candidates in the current search window.
            </p>}
            {data.items.length === 0 && <p className="text-sm text-slate-500">No tenders match these filters.</p>}
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              {data.items.map(({ tender, match }) => match && (
                <Card key={tender.id}>
                  <CardHeader>
                    <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
                      <EligibilityBadge status={match.eligibility.status} />
                      <span>{match.relevance.score}/100 relevance</span>
                    </div>
                    <CardTitle>{tender.title || tender.external_id}</CardTitle>
                    <p className="text-sm text-slate-500">{deadlineLabel(tender)}</p>
                  </CardHeader>
                  <CardContent className="space-y-2 text-sm">
                    {match.relevance.reasons.slice(0, 2).map((reason) => <p key={reason}>{reason}</p>)}
                    {[...match.eligibility.eligibility_concerns, ...match.eligibility.missing_requirements].length > 0 && (
                      <p className="text-slate-500">
                        Review {[...match.eligibility.eligibility_concerns, ...match.eligibility.missing_requirements].slice(0, 2).join(", ")}
                      </p>
                    )}
                    <Link to={"/tenders/" + tender.id} className="inline-block font-medium text-teal-700 underline dark:text-teal-400">
                      View match explanation
                    </Link>
                  </CardContent>
                </Card>
              ))}
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
