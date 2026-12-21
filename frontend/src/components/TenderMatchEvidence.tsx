import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { EligibilityStatus, MatchResult, TenderMatch } from "@/lib/api";

export const eligibilityLabels: Record<EligibilityStatus, string> = {
  meets_verified_requirements: "Meets verified requirements",
  does_not_meet_requirements: "Does not meet requirements",
  requires_verification: "Requires verification",
};

const dimensions: Record<string, string> = {
  industry: "Industry",
  product_service: "Products and services",
  technical: "Technical capability",
  geography: "Preferred location",
  tender_value: "Preferred tender value",
};

export function safeSourceLink(value: string | null, page?: number) {
  if (!value) return null;
  try {
    const url = new URL(value);
    if ((url.protocol !== "https:" && url.protocol !== "http:") || url.username || url.password) return null;
    if (page) url.hash = '#page=' + page;
    return url.toString();
  } catch {
    return null;
  }
}

export function deadlineLabel(tender: TenderMatch["tender"]) {
  if (tender.deadline_unresolved) return "Deadline requires verification";
  if (tender.submission_deadline) {
    return new Intl.DateTimeFormat("en-IN", {
      dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Kolkata",
    }).format(new Date(tender.submission_deadline)) + " IST";
  }
  if (tender.submission_date) return tender.submission_date + " (time unspecified)";
  return "Deadline unavailable";
}

export function EligibilityBadge({ status }: { status: EligibilityStatus }) {
  const variant = status === "meets_verified_requirements" ? "teal" :
    status === "does_not_meet_requirements" ? "danger" : "amber";
  return <Badge variant={variant}>{eligibilityLabels[status]}</Badge>;
}

function comparison(value: MatchResult["eligibility"]["checks"][number]["reported"]) {
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return value.join(", ");
  if (value?.amount) return [value.currency, value.amount].filter(Boolean).join(" ");
  if (value?.value) return [value.value, value.unit].filter(Boolean).join(" ");
  return null;
}

export function TenderMatchEvidence({ match }: { match: MatchResult }) {
  return (
    <div className="grid gap-5 lg:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle>Relevance breakdown</CardTitle>
          <p className="text-sm text-slate-500">{match.relevance.meaning}</p>
          <p className="text-2xl font-semibold">{match.relevance.score}/100</p>
        </CardHeader>
        <CardContent className="space-y-4 text-sm">
          <dl className="space-y-3">
            {match.relevance.breakdown.map((item) => (
              <div key={item.key} className="border-b border-slate-200 pb-2 dark:border-slate-800">
                <div className="flex justify-between gap-2">
                  <dt className="font-medium">{dimensions[item.key] ?? item.key}</dt>
                  <dd>{item.points}/{item.weight}</dd>
                </div>
                <p className="text-slate-500">{item.reason}</p>
              </div>
            ))}
          </dl>
          {match.relevance.matching_capabilities.length > 0 && (
            <div>
              <h3 className="font-medium">Matching business capabilities</h3>
              <ul className="mt-1 list-disc space-y-1 pl-5">
                {match.relevance.matching_capabilities.map((capability, index) => (
                  <li key={capability.dimension + capability.capability + index}>
                    {capability.capability} <span className="text-slate-500">({capability.matched_terms.join(", ")})</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Mandatory eligibility</CardTitle>
          <div><EligibilityBadge status={match.eligibility.status} /></div>
        </CardHeader>
        <CardContent className="space-y-4 text-sm">
          {match.eligibility.checks.map((check) => (
            <div key={check.key} className="border-b border-slate-200 pb-3 last:border-0 dark:border-slate-800">
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="font-medium">{check.label}</h3>
                <EligibilityBadge status={check.status} />
              </div>
              <p className="mt-1 text-slate-600 dark:text-slate-300">{check.reason}</p>
              {comparison(check.required) && <p className="mt-1 text-xs text-slate-500">Tender minimum {comparison(check.required)}</p>}
              {comparison(check.reported) && <p className="mt-1 text-xs text-slate-500">Profile declaration {comparison(check.reported)}</p>}
              {check.evidence.length > 0 && (
                <details className="mt-2">
                  <summary className="cursor-pointer font-medium text-teal-700 dark:text-teal-400">Source evidence</summary>
                  <ul className="mt-2 space-y-2">
                    {check.evidence.map((ref, index) => {
                      const href = safeSourceLink(ref.source_url, ref.page_number);
                      return (
                        <li key={ref.document_ref + "-" + ref.page_number + "-" + index}>
                          {href && <a href={href} target="_blank" rel="noreferrer" className="underline">Page {ref.page_number}</a>}
                          <blockquote className="mt-1 border-l-2 border-slate-200 pl-2 text-slate-500">{ref.excerpt}</blockquote>
                        </li>
                      );
                    })}
                  </ul>
                </details>
              )}
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
