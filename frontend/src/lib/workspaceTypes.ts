import type { EligibilityStatus, TenderMatch } from "./api";

export interface Page<T> { items: T[]; total: number; page: number; limit: number }
export interface CatalogTender {
  id: string;
  external_id: string;
  title: string | null;
  reference_number?: string | null;
  government_department?: string | null;
  location?: string | null;
  source_portal?: string | null;
  status?: string | null;
  estimated_value?: string | null;
  emd_amount?: string | null;
  submission_deadline?: string | null;
  field_status?: { submission_deadline?: string };
  personal_score?: number;
  personal_eligibility?: EligibilityStatus;
}
export type TrackingStatus = "saved" | "reviewing" | "preparing" | "submitted" | "passed";
export interface ShortlistEdit { notes?: string; tracking_status?: TrackingStatus; mark_seen?: boolean }
export interface Milestone {
  kind: "submission" | "opening" | "pre_bid";
  at: string | null;
  local_date: string;
  remaining_days: number;
  expired: boolean;
  closed: boolean;
}
export interface SavedTender {
  tender: TenderMatch["tender"];
  notes: string;
  tracking_status: TrackingStatus;
  tender_status: string | null;
  modified: boolean;
  events: Milestone[];
}
export interface TenderVersion {
  id: string;
  number: number;
  created_at: string;
  changed_fields: string[];
  source_url: string | null;
  submission_deadline: string | null;
  deadline_precision: string | null;
  corrigendum_urls: string[];
}
export interface CalendarEvent extends Milestone { tender_id: string; title: string }
export interface Deadlines { items: CalendarEvent[]; upcoming: CalendarEvent[]; today: string; unverified: number }
export interface Preferences { reminder_days: number[]; match_threshold: number }
export interface Alert {
  id: string; tender_id: string; title: string; body: string; kind: string; created_at: string; is_read: boolean;
}
export interface AutomationRun {
  id: string; job: string; status: string; started_at: string; finished_at?: string; counts?: Record<string, number>; error?: string;
}
