import { useEffect, useState, type FormEvent } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/context/AuthContext";
import { api, ApiError, type BusinessProfile, type BusinessProfileInput, type RegistrationStatus } from "@/lib/api";

const listFields = [
  ["products", "Products"],
  ["services", "Services"],
  ["locations", "Operating locations"],
  ["certifications", "Certifications"],
  ["technical_capabilities", "Technical capabilities"],
  ["preferred_locations", "Preferred tender locations"],
] as const;

const moneyFields = [
  ["annual_turnover_inr", "Annual turnover (INR)"],
  ["preferred_tender_min_inr", "Minimum tender value (INR)"],
  ["preferred_tender_max_inr", "Maximum tender value (INR)"],
] as const;

const controlClass = "w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950";
const fieldClass = "space-y-1.5 text-sm font-medium";

function profileFromForm(form: HTMLFormElement): BusinessProfileInput {
  const data = new FormData(form);
  const value = (field: string) => String(data.get(field) ?? "").trim();
  const list = (field: string) => value(field).split(/\r?\n/).map((item) => item.trim()).filter(Boolean);
  const years = value("experience_years");
  const status = value("registration_status") as RegistrationStatus | "";
  return {
    name: value("name"),
    business_type: value("business_type") || null,
    industry: value("industry") || null,
    products: list("products"),
    services: list("services"),
    locations: list("locations"),
    certifications: list("certifications"),
    technical_capabilities: list("technical_capabilities"),
    preferred_locations: list("preferred_locations"),
    experience_years: years ? Number(years) : null,
    annual_turnover_inr: value("annual_turnover_inr") || null,
    preferred_tender_min_inr: value("preferred_tender_min_inr") || null,
    preferred_tender_max_inr: value("preferred_tender_max_inr") || null,
    registration_status: status || null,
    other_registration: status === "other" ? value("other_registration") || null : null,
  };
}

function ProfileForm({ profile, companyName, onSave }: {
  profile: BusinessProfile | null;
  companyName: string;
  onSave: (profile: BusinessProfileInput) => Promise<void>;
}) {
  const [status, setStatus] = useState(profile?.registration_status ?? "");
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ text: string; error: boolean } | null>(null);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage(null);
    setSaving(true);
    try {
      await onSave(profileFromForm(event.currentTarget));
      setMessage({ text: "Business profile saved.", error: false });
    } catch (error) {
      setMessage({ text: error instanceof Error ? error.message : "Could not save the profile.", error: true });
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={save} onChange={() => setMessage(null)}>
      <fieldset disabled={saving} className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-2">
          <label className={fieldClass}>
            <span>Business name</span>
            <Input name="name" defaultValue={profile?.name ?? companyName} maxLength={160} required />
          </label>
          <label className={fieldClass}>
            <span>Business type</span>
            <Input name="business_type" defaultValue={profile?.business_type ?? ""} maxLength={160} />
          </label>
          <label className={fieldClass}>
            <span>Industry</span>
            <Input name="industry" defaultValue={profile?.industry ?? ""} maxLength={160} />
          </label>
          <label className={fieldClass}>
            <span>Years of experience</span>
            <Input name="experience_years" type="number" min={0} max={200} step={1} defaultValue={profile?.experience_years ?? ""} />
          </label>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <p className="text-sm text-slate-500 sm:col-span-2">Enter one item per line in each list.</p>
          {listFields.map(([name, label]) => (
            <label key={name} className={fieldClass}>
              <span>{label}</span>
              <textarea name={name} className={controlClass} rows={3} defaultValue={profile?.[name].join("\n") ?? ""} />
            </label>
          ))}
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          {moneyFields.map(([name, label]) => (
            <label key={name} className={fieldClass}>
              <span>{label}</span>
              <Input name={name} inputMode="decimal" pattern="[0-9]+([.][0-9]{1,2})?" maxLength={19} defaultValue={profile?.[name] ?? ""} />
            </label>
          ))}
          <label className={fieldClass}>
            <span>Registration status</span>
            <select name="registration_status" className={controlClass} value={status}
              onChange={(event) => setStatus(event.target.value as RegistrationStatus | "")}>
              <option value="">Select status</option>
              <option value="msme">MSME / Udyam registered</option>
              <option value="other">Other registration</option>
              <option value="pending">Registration pending</option>
              <option value="unregistered">Unregistered</option>
            </select>
          </label>
          {status === "other" && (
            <label className={fieldClass}>
              <span>Other registration type</span>
              <Input name="other_registration" defaultValue={profile?.other_registration ?? ""} maxLength={160} required />
            </label>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <Button type="submit">{saving ? "Saving…" : "Save profile"}</Button>
          {message && (
            <p role={message.error ? "alert" : "status"} className={message.error ? "text-sm text-red-600" : "text-sm text-teal-600"}>
              {message.text}
            </p>
          )}
        </div>
      </fieldset>
    </form>
  );
}

function ProfileContent({ companyName }: { companyName: string }) {
  const { authorized } = useAuth();
  const [profile, setProfile] = useState<BusinessProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    void authorized((token) => api.getBusinessProfile(token, controller.signal))
      .then((result) => { if (!controller.signal.aborted) setProfile(result); })
      .catch((err) => {
        if (!controller.signal.aborted && !(err instanceof ApiError && err.status === 404)) {
          setError(err instanceof Error ? err.message : "Could not load the profile.");
        }
      })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [authorized, attempt]);

  async function save(payload: BusinessProfileInput) {
    setProfile(await authorized((token) => api.saveBusinessProfile(token, payload, profile !== null)));
  }

  if (loading) return <p role="status">Loading business profile…</p>;
  if (error) return <div className="space-y-3"><p role="alert">{error}</p><Button onClick={() => setAttempt(attempt + 1)}>Retry</Button></div>;
  return <ProfileForm profile={profile} companyName={companyName} onSave={save} />;
}

export function BusinessProfilePage() {
  const { user } = useAuth();
  return (
    <AppShell mode="customer" title="Business Profile" subtitle="Manage your business details and tender preferences">
      <Card className="max-w-4xl dark:border-slate-800 dark:bg-slate-900">
        <CardHeader>
          <CardTitle>Business details</CardTitle>
          <CardDescription>Your profile is private to your account.</CardDescription>
        </CardHeader>
        <CardContent>
          {user && <ProfileContent key={user.id} companyName={user.company_name ?? ""} />}
        </CardContent>
      </Card>
    </AppShell>
  );
}
