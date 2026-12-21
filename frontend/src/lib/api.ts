const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") ||
  `${window.location.protocol}//${window.location.hostname}:8000/api/v1`;

export type UserRole = "customer" | "admin";

export interface User {
  id: string;
  full_name: string;
  email: string;
  role: UserRole;
  company_name?: string | null;
  is_active: boolean;
  created_at: string;
}

export interface Registration {
  full_name: string;
  email: string;
  password: string;
  company_name?: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface AdminOverview {
  users_count: number;
  tenders_count: number;
  demo_tenders_count: number;
  ingestion_jobs_count: number;
}

export type RegistrationStatus = "msme" | "other" | "pending" | "unregistered";

export interface BusinessProfileInput {
  name: string;
  business_type: string | null;
  industry: string | null;
  products: string[];
  services: string[];
  locations: string[];
  experience_years: number | null;
  annual_turnover_inr: string | null;
  certifications: string[];
  technical_capabilities: string[];
  preferred_tender_min_inr: string | null;
  preferred_tender_max_inr: string | null;
  preferred_locations: string[];
  registration_status: RegistrationStatus | null;
  other_registration: string | null;
}

export interface BusinessProfile extends BusinessProfileInput {
  id: string;
  created_at: string;
  updated_at: string;
}

export type EligibilityStatus = "meets_verified_requirements" | "does_not_meet_requirements" | "requires_verification";

export interface RequirementEvidence {
  source_url: string;
  document_ref: string;
  page_number: number;
  excerpt: string;
}

export interface MatchResult {
  eligibility: {
    status: EligibilityStatus;
    missing_requirements: string[];
    eligibility_concerns: string[];
    checks: {
      key: string;
      label: string;
      status: EligibilityStatus;
      reason: string;
      required: { amount?: string; currency?: string; value?: string; unit?: string } | null;
      reported: { amount?: string; currency?: string; value?: string; unit?: string } | string[] | string | null;
      evidence: RequirementEvidence[];
    }[];
  };
  relevance: {
    score: number;
    meaning: string;
    reasons: string[];
    breakdown: { key: string; weight: number; points: number; reason: string }[];
    matching_capabilities: { dimension: string; capability: string; matched_terms: string[] }[];
  };
}

export interface TenderMatch {
  tender: {
    id: string;
    external_id: string;
    title: string | null;
    source_url: string | null;
    source_portal: string | null;
    issuing_organization: string | null;
    location: string | null;
    document_urls: string[];
    active: boolean;
    deadline_unresolved: boolean;
    submission_date: string | null;
    submission_deadline: string | null;
    estimated_value_inr: string | null;
  };
  match: MatchResult | null;
}

export interface MatchList {
  items: TenderMatch[];
  candidate_count: number;
  candidate_window_limited: boolean;
  profile_required: boolean;
}

export class ApiError extends Error {
  constructor(public readonly status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, options: RequestInit = {}, token?: string): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(`${API_BASE_URL}${path}`, { ...options, headers });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = body?.detail;
    const message = typeof detail === "string"
      ? detail
      : Array.isArray(detail) && typeof detail[0]?.msg === "string"
        ? detail[0].msg.replace(/^Value error, /, "")
        : `Request failed (HTTP ${response.status}).`;
    throw new ApiError(response.status, message);
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

function sessionRequest<T>(path: string, data?: object, token?: string) {
  return request<T>(`/auth/${path}`, {
    method: "POST",
    credentials: "include",
    body: data ? JSON.stringify(data) : undefined,
  }, token);
}

export const api = {
  catalog: (token: string, query: URLSearchParams, signal?: AbortSignal) =>
    request<Page<CatalogTender>>(`/tenders?${query}`, { signal }, token),
  shortlists: (token: string, page: number, signal?: AbortSignal) =>
    request<Page<SavedTender>>(`/shortlists?page=${page}`, { signal }, token),
  saveShortlist: (token: string, id: string) => request(`/shortlists/${encodeURIComponent(id)}`, { method: 'PUT' }, token),
  editShortlist: (token: string, id: string, edit: ShortlistEdit) =>
    request(`/shortlists/${encodeURIComponent(id)}`, { method: 'PATCH', body: JSON.stringify(edit) }, token),
  removeShortlist: (token: string, id: string) => request<void>(`/shortlists/${encodeURIComponent(id)}`, { method: 'DELETE' }, token),
  shortlistVersions: (token: string, id: string, page: number, signal?: AbortSignal) =>
    request<Page<TenderVersion>>(`/shortlists/${encodeURIComponent(id)}/versions?page=${page}`, { signal }, token),
  deadlines: (token: string, range: URLSearchParams, signal?: AbortSignal) =>
    request<Deadlines>(`/deadlines?${range}`, { signal }, token),
  notificationPreferences: (token: string, signal?: AbortSignal) => request<Preferences>('/notification-preferences', { signal }, token),
  updateNotificationPreferences: (token: string, prefs: Preferences) =>
    request<Preferences>('/notification-preferences', { method: 'PUT', body: JSON.stringify(prefs) }, token),
  notifications: (token: string, page: number, unread: boolean, signal?: AbortSignal) =>
    request<Page<Alert> & { unread: number }>(`/notifications?page=${page}&unread_only=${unread}`, { signal }, token),
  readNotification: (token: string, id: string) =>
    request<void>(`/notifications/${encodeURIComponent(id)}/read`, { method: 'PATCH' }, token),
  automationRuns: (token: string, page: number, signal?: AbortSignal) =>
    request<Page<AutomationRun>>(`/admin/automation/runs?page=${page}`, { signal }, token),
  login: (email: string, password: string) => sessionRequest<TokenResponse>("login", { email, password }),
  register: (payload: Registration) => sessionRequest<TokenResponse>("register", payload),
  refresh: () => sessionRequest<TokenResponse>("refresh"),
  logout: (token?: string) => sessionRequest<void>("logout", undefined, token),
  me: (token: string) => request<User>("/auth/me", {}, token),
  adminOverview: (token: string) => request<AdminOverview>("/admin/overview", {}, token),
  getBusinessProfile: (token: string, signal?: AbortSignal) =>
    request<BusinessProfile>("/businesses/me", { signal }, token),
  saveBusinessProfile: (token: string, profile: BusinessProfileInput, exists: boolean) =>
    request<BusinessProfile>("/businesses/me", {
      method: exists ? "PUT" : "POST",
      body: JSON.stringify(profile),
    }, token),
  recommendations: (token: string, filters: URLSearchParams, signal?: AbortSignal) =>
    request<MatchList>(`/matches?${filters}`, { signal }, token),
  tenderMatch: (token: string, tenderId: string, signal?: AbortSignal) =>
    request<TenderMatch & { profile_required: boolean }>(`/tenders/${encodeURIComponent(tenderId)}/match`, { signal }, token),
};
import type { Alert, AutomationRun, CatalogTender, Deadlines, Page, Preferences, SavedTender, ShortlistEdit, TenderVersion } from './workspaceTypes';

