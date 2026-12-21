import { Button } from "@/components/ui/button";
import type { Milestone } from "@/lib/workspaceTypes";

export const fieldStyle = "min-h-10 w-full rounded-md border border-slate-300 bg-transparent px-3 py-2 text-sm dark:border-slate-700";
export const istToday = () => new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date());
export const dateLabel = (value: string) => new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeZone: "Asia/Kolkata" }).format(new Date(value));
export const timeLabel = (value: string) => new Intl.DateTimeFormat("en-IN", {
  dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Kolkata",
}).format(new Date(value));
export const milestoneNames = { submission: "Submission deadline", opening: "Bid opening", pre_bid: "Pre-bid meeting" };

export function milestoneLabel(event: Milestone) {
  return [
    event.at ? timeLabel(event.at) + " IST" : dateLabel(event.local_date) + " · time unverified",
    event.closed ? "Tender closed" : event.expired ? "Expired" : event.remaining_days === 0
      ? "Today" : event.remaining_days + (event.remaining_days === 1 ? " day left" : " days left"),
  ].join(" · ");
}

export function Pagination({ page, limit, total, change, pending = false }: {
  page: number; limit: number; total: number; change: (page: number) => void; pending?: boolean;
}) {
  if (!total && page === 1) return null;
  return <nav aria-label="Pagination" className="flex items-center gap-3 text-sm">
    <Button variant="outline" size="sm" disabled={pending || page <= 1} onClick={() => change(page - 1)}>Previous</Button>
    <span>Page {page} of {Math.max(1, Math.ceil(total / limit))}</span>
    <Button variant="outline" size="sm" disabled={pending || page >= 500 || page * limit >= total} onClick={() => change(page + 1)}>Next</Button>
  </nav>;
}
