import { useCallback, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { fieldStyle, istToday, milestoneLabel, milestoneNames } from "@/components/WorkspaceControls";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/lib/api";
import { requestError, useWorkspaceRequest } from "@/lib/useWorkspaceRequest";
import type { CalendarEvent, Preferences } from "@/lib/workspaceTypes";

const loadPreferences = (token: string, signal: AbortSignal) => api.notificationPreferences(token, signal);
const loadUpcoming = (token: string, signal: AbortSignal) => api.deadlines(token, new URLSearchParams(), signal);
const weekdays = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

function dateKey(date: Date) { return date.toISOString().slice(0, 10); }

function EventList({ items }: { items: CalendarEvent[] }) {
  if (!items.length) return <p className="text-sm text-slate-500">No upcoming verified milestones for saved tenders.</p>;
  return <ul className="space-y-2 text-sm">{items.map((item) => <li key={item.tender_id + item.kind}>
    <Link className="font-medium underline" to={"/tenders/" + item.tender_id}>{item.title}</Link>
    <p>{milestoneNames[item.kind]} · {milestoneLabel(item)}</p>
  </li>)}</ul>;
}

export function UpcomingDeadlines({ items }: { items?: CalendarEvent[] }) {
  return <Card><CardHeader><CardTitle>Upcoming deadlines and milestones</CardTitle></CardHeader>
    <CardContent>{items && <EventList items={items} />}</CardContent>
  </Card>;
}

export function DashboardDeadlines() {
  const { data, error, pending } = useWorkspaceRequest(loadUpcoming);
  return <section className="space-y-2">
    <Link to="/deadlines" className="text-sm underline">Open deadline calendar</Link>
    {pending && <p role="status" className="text-sm">Loading upcoming deadlines…</p>}
    {error && <ErrorState message={error} />}
    <UpcomingDeadlines items={data?.upcoming} />
  </section>;
}

function PreferenceForm({ initial }: { initial: Preferences }) {
  const { authorized } = useAuth();
  const [days, setDays] = useState(initial.reminder_days.join(", "));
  const [threshold, setThreshold] = useState(initial.match_threshold);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage("");
    setError("");
    const entries = days.trim() ? days.split(",").map((day) => day.trim()) : [];
    if (entries.length > 12 || entries.some((day) => !/^\d{1,2}$/.test(day) || Number(day) > 90)) {
      setError("Enter up to 12 comma-separated whole numbers from 0 to 90.");
      return;
    }
    setSaving(true);
    try {
      const result = await authorized((token) => api.updateNotificationPreferences(token, {
        reminder_days: entries.map(Number), match_threshold: threshold,
      }));
      setDays(result.reminder_days.join(", "));
      setThreshold(result.match_threshold);
      setMessage("Notification settings saved.");
    } catch (failure) { setError(requestError(failure)); }
    finally { setSaving(false); }
  }

  return <form onSubmit={(event) => void submit(event)} className="space-y-3">
    <label className="block text-sm">Reminder days before submission
      <input className={fieldStyle} value={days} onChange={(event) => setDays(event.target.value)} maxLength={62} />
    </label>
    <p className="text-sm text-slate-500">Separate days with commas. Use 0 for the due date or leave blank to turn off deadline reminders.</p>
    <label className="block text-sm">Minimum relevance for new tender notifications
      <input className={fieldStyle} type="number" min={0} max={100} required value={Number.isNaN(threshold) ? "" : threshold}
        onChange={(event) => setThreshold(event.target.valueAsNumber)} />
    </label>
    <Button type="submit" size="sm" disabled={saving}>Save notification settings</Button>
    {message && <p role="status" className="text-sm">{message}</p>}
    {error && <ErrorState message={error} />}
  </form>;
}

export function DeadlineCalendarPage() {
  const [month, setMonth] = useState(() => new Date(istToday().slice(0, 7) + "-01T00:00:00Z"));
  const year = month.getUTCFullYear();
  const index = month.getUTCMonth();
  const start = dateKey(month);
  const end = dateKey(new Date(Date.UTC(year, index + 1, 0)));
  const load = useCallback((token: string, signal: AbortSignal) =>
    api.deadlines(token, new URLSearchParams({ start, end }), signal), [start, end]);
  const { data, error, pending } = useWorkspaceRequest(load);
  const prefs = useWorkspaceRequest(loadPreferences);
  const days = Array.from({ length: Number(end.slice(-2)) }, (_, offset) => dateKey(new Date(Date.UTC(year, index, offset + 1))));
  const label = month.toLocaleDateString("en-IN", { month: "long", year: "numeric", timeZone: "UTC" });

  return <AppShell mode="customer" title="Deadline Calendar" subtitle="Shortlisted tender dates in Indian Standard Time.">
    <div className="space-y-4">
      {pending && <p role="status">Loading deadlines…</p>}
      {error && <ErrorState message={error} />}
      <UpcomingDeadlines items={data?.upcoming} />
      {!!data?.unverified && <p className="text-sm">{data.unverified} saved tenders have an unverified submission date.</p>}
      <Card><CardHeader><div className="flex flex-wrap items-center justify-between gap-3">
        <CardTitle>{label}</CardTitle>
        <div className="flex gap-2">
          <Button size="sm" variant="outline" onClick={() => setMonth(new Date(Date.UTC(year, index - 1, 1)))}>Previous month</Button>
          <Button size="sm" variant="outline" onClick={() => setMonth(new Date(Date.UTC(year, index + 1, 1)))}>Next month</Button>
        </div>
      </div></CardHeader><CardContent className="overflow-x-auto">
        <div className="grid min-w-[36rem] grid-cols-7 gap-1">
          {weekdays.map((day) => <div className="p-1 text-center text-sm font-medium" key={day}>{day}</div>)}
          {Array.from({ length: month.getUTCDay() }, (_, day) => <div key={"blank" + day} />)}
          {days.map((day) => <div className={"min-h-20 rounded border p-1 text-xs " + (day === data?.today ? "border-teal-600" : "")} key={day}>
            <time dateTime={day}>{Number(day.slice(-2))}</time>
            {data?.items.filter((event) => event.local_date === day).map((event) =>
              <Link className="mt-1 block break-words rounded bg-slate-100 p-1 underline dark:bg-slate-800"
                key={event.tender_id + event.kind} to={"/tenders/" + event.tender_id} title={milestoneLabel(event)}>
                {milestoneNames[event.kind]} · {event.title}{event.expired ? " · Expired" : ""}
              </Link>)}
          </div>)}
        </div>
      </CardContent></Card>
      <Card><CardHeader><CardTitle>Notification settings</CardTitle></CardHeader><CardContent>
        {prefs.error && <ErrorState message={prefs.error} />}
        {prefs.pending && <p role="status">Loading settings…</p>}
        {prefs.data && <PreferenceForm initial={prefs.data} />}
      </CardContent></Card>
    </div>
  </AppShell>;
}
