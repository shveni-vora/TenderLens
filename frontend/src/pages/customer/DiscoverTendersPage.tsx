import { useCallback, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { dateLabel, fieldStyle, Pagination, timeLabel } from "@/components/WorkspaceControls";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { api } from "@/lib/api";
import { useWorkspaceRequest } from "@/lib/useWorkspaceRequest";

const fields = [
  ["title", "Tender title", "text"], ["reference", "Reference number", "text"], ["department", "Government department", "text"],
  ["industry", "Industry", "text"], ["product_category", "Product category", "text"], ["service_category", "Service category", "text"],
  ["location", "Location", "text"], ["source", "Data source", "text"],
  ["value_min", "Minimum estimated value (INR)", "number"], ["value_max", "Maximum estimated value (INR)", "number"],
  ["emd_min", "Minimum EMD (INR)", "number"], ["emd_max", "Maximum EMD (INR)", "number"],
  ["published_from", "Publication from (IST)", "date"], ["published_to", "Publication through (IST)", "date"],
  ["deadline_from", "Deadline from (IST)", "date"], ["deadline_to", "Deadline through (IST)", "date"],
  ["min_score", "Minimum business relevance (0–100)", "number"],
];

const eligibility = {
  meets_verified_requirements: "Meets verified requirements",
  does_not_meet_requirements: "Does not meet requirements",
  requires_verification: "Requires verification",
};

export function DiscoverTendersPage() {
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const load = useCallback((token: string, signal: AbortSignal) => {
    const params = new URLSearchParams(query);
    params.set("page", String(page));
    return api.catalog(token, params, signal);
  }, [query, page]);
  const { data, error, pending, refresh } = useWorkspaceRequest(load);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const params = new URLSearchParams();
    for (const [key, value] of new FormData(event.currentTarget)) {
      if (typeof value === "string" && value.trim()) params.set(key, value.trim());
    }
    if (query === params.toString() && page === 1) refresh();
    setQuery(params.toString());
    setPage(1);
  }

  return <AppShell mode="customer" title="Discover Tenders" subtitle="Search published tender notices by keyword and filter.">
    <div className="space-y-5">
      <Card><CardContent className="pt-6">
        <form onSubmit={submit} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-[1fr_auto_auto] sm:items-end">
            <label className="text-sm">Keywords<input className={fieldStyle} name="q" type="search" maxLength={180} /></label>
            <label className="text-sm">Sort by<select className={fieldStyle} name="sort" defaultValue="newest">
              <option value="newest">Newest publication</option><option value="deadline">Submission deadline</option>
              <option value="value_asc">Estimated value, low to high</option><option value="value_desc">Estimated value, high to low</option>
              <option value="keyword">Keyword relevance</option><option value="relevance">Business relevance</option>
            </select></label>
            <Button type="submit">Search</Button>
          </div>
          <details><summary className="cursor-pointer text-sm font-medium">More filters</summary>
            <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {fields.map(([name, label, type]) => <label className="text-sm" key={name}>{label}
                <input className={fieldStyle} name={name} type={type} maxLength={name === "source" ? 80 : 150}
                  min={type === "number" ? 0 : undefined} max={name === "min_score" ? 100 : undefined}
                  step={type === "number" ? "0.01" : undefined} />
              </label>)}
              <label className="text-sm">Tender status<select name="status" className={fieldStyle}>
                <option value="">Any status</option>
                {["open", "closed", "cancelled", "awarded", "archived", "unknown"].map((status) => <option key={status} value={status}>{status}</option>)}
              </select></label>
              <label className="text-sm">Eligibility status<select name="eligibility" className={fieldStyle}>
                <option value="">Any eligibility</option>
                {Object.entries(eligibility).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
              </select></label>
            </div>
          </details>
        </form>
      </CardContent></Card>
      {pending && <p role="status">Loading tenders…</p>}
      {error && <ErrorState message={error} />}
      {data && <>
        <p className="text-sm">{data.total} {data.total === 1 ? "tender" : "tenders"} found</p>
        {!data.items.length && <p className="text-sm text-slate-500">No published tenders match these filters.</p>}
        <div className="grid gap-3 md:grid-cols-2">
          {data.items.map((tender) => <Card key={tender.id}>
            <CardHeader><CardTitle className="text-base"><Link className="underline" to={"/tenders/" + tender.id}>{tender.title || tender.external_id}</Link></CardTitle></CardHeader>
            <CardContent className="space-y-1 text-sm">
              <p>{[tender.reference_number || tender.external_id, tender.source_portal, tender.status || "Status unverified"].filter(Boolean).join(" · ")}</p>
              <p>{[tender.government_department, tender.location].filter(Boolean).join(" · ")}</p>
              <p>{tender.submission_deadline ? "Submission " + (tender.field_status?.submission_deadline === "date_only"
                ? dateLabel(tender.submission_deadline) + " · time unverified" : timeLabel(tender.submission_deadline) + " IST") : "Submission deadline unverified"}</p>
              {tender.estimated_value && <p>Estimated value INR {tender.estimated_value}</p>}
              {tender.emd_amount && <p>EMD INR {tender.emd_amount}</p>}
              {tender.personal_score !== undefined && <p>Business relevance {tender.personal_score}/100
                {tender.personal_eligibility && " · " + eligibility[tender.personal_eligibility]}</p>}
            </CardContent>
          </Card>)}
        </div>
        <Pagination page={data.page} limit={data.limit} total={data.total} change={setPage} pending={pending} />
      </>}
    </div>
  </AppShell>;
}
