import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { ThemeProvider } from "@/context/ThemeContext";
import { DeadlineCalendarPage } from "@/pages/customer/DeadlineCalendarPage";
import { DiscoverTendersPage } from "@/pages/customer/DiscoverTendersPage";
import { NotificationsPage } from "@/pages/customer/NotificationsPage";
import { ShortlistedTendersPage } from "@/pages/customer/ShortlistedTendersPage";
import { TenderDetailsPage } from "@/pages/customer/TenderDetailsPage";

const fixture = vi.hoisted(() => ({
  catalog: vi.fn(), tenderMatch: vi.fn(), saveShortlist: vi.fn(), shortlists: vi.fn(),
  editShortlist: vi.fn(), removeShortlist: vi.fn(), shortlistVersions: vi.fn(), deadlines: vi.fn(),
  notificationPreferences: vi.fn(), updateNotificationPreferences: vi.fn(), notifications: vi.fn(), readNotification: vi.fn(),
  authorized: <T,>(request: (token: string) => Promise<T>) => request("customer-token"),
}));
vi.mock("@/context/AuthContext", () => ({
  useAuth: () => ({ authorized: fixture.authorized, user: { full_name: "Customer", role: "customer" }, logout: vi.fn() }),
}));
vi.mock("@/lib/api", () => ({ api: fixture }));

const id = "0123456789abcdef01234567";
const tender = {
  id, external_id: "2026-001", title: "Tourism computer supplies", source_url: null, source_portal: "rajasthan_sppp",
  issuing_organization: null, location: "Jaipur", document_urls: [], active: true, deadline_unresolved: false,
  submission_date: "2026-12-26", submission_deadline: null, estimated_value_inr: null,
};
const event = { kind: "submission", local_date: "2026-12-26", at: null, remaining_days: 5, expired: false, closed: false };
const page = (items: unknown[]) => ({ items, page: 1, limit: 20, total: items.length });

function open(path: string) {
  render(<ThemeProvider><MemoryRouter initialEntries={[path]}><Routes>
    <Route path="/tenders" element={<DiscoverTendersPage />} />
    <Route path="/tenders/:id" element={<TenderDetailsPage />} />
    <Route path="/shortlisted" element={<ShortlistedTendersPage />} />
    <Route path="/deadlines" element={<DeadlineCalendarPage />} />
    <Route path="/notifications" element={<NotificationsPage />} />
  </Routes></MemoryRouter></ThemeProvider>);
}

describe("customer workspace", () => {
  it("searches with API filters, saves a tender and updates the shortlist", async () => {
    fixture.catalog.mockResolvedValue(page([tender]));
    fixture.tenderMatch.mockResolvedValue({ tender, match: null, profile_required: true });
    fixture.saveShortlist.mockResolvedValue({ saved: true });
    fixture.shortlists.mockResolvedValue(page([{ tender, notes: "", tracking_status: "saved", modified: true, events: [event] }]));
    fixture.shortlistVersions.mockResolvedValue(page([{ id, number: 2, created_at: "2026-12-21T11:00:00Z",
      changed_fields: ["submission_deadline"], source_url: null, corrigendum_urls: [] }]));
    fixture.editShortlist.mockResolvedValue({ saved: true });
    fixture.removeShortlist.mockImplementation(async () => { fixture.shortlists.mockResolvedValue(page([])); });
    open("/tenders");
    fireEvent.change(screen.getByLabelText("Keywords"), { target: { value: "computer supplies" } });
    fireEvent.change(screen.getByLabelText("Reference number"), { target: { value: "2026" } });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    await waitFor(() => {
      expect(fixture.catalog.mock.lastCall?.[0]).toBe("customer-token");
      expect(fixture.catalog.mock.lastCall?.[1].get("q")).toBe("computer supplies");
      expect(fixture.catalog.mock.lastCall?.[1].get("reference")).toBe("2026");
    });
    fireEvent.click(await screen.findByRole("link", { name: tender.title }));
    fireEvent.click(await screen.findByRole("button", { name: "Save to shortlist" }));
    expect(fixture.saveShortlist).toHaveBeenCalledWith("customer-token", id);
    fireEvent.click(await screen.findByRole("link", { name: "Saved to shortlist" }));
    const notes = await screen.findByLabelText("Personal notes");
    fireEvent.change(notes, { target: { value: "Review scope" } });
    fireEvent.change(screen.getByLabelText("Tracking status"), { target: { value: "reviewing" } });
    fireEvent.click(screen.getByRole("button", { name: "Save changes" }));
    await waitFor(() => expect(fixture.editShortlist).toHaveBeenCalledWith("customer-token", id, { notes: "Review scope", tracking_status: "reviewing" }));
    fireEvent.click(screen.getByRole("button", { name: "Tender modifications" }));
    expect(await screen.findByText("submission deadline")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Remove tender" }));
    expect(await screen.findByText(/No saved tenders/)).toBeInTheDocument();
  });

  it("navigates the calendar and saves reminder settings", async () => {
    fixture.deadlines.mockResolvedValue({ items: [], upcoming: [{ ...event, tender_id: id, title: tender.title }], today: event.local_date, unverified: 0 });
    fixture.notificationPreferences.mockResolvedValue({ reminder_days: [7, 3, 1], match_threshold: 60 });
    fixture.updateNotificationPreferences.mockResolvedValue({ reminder_days: [4, 0], match_threshold: 60 });
    open("/deadlines");
    expect(await screen.findByText(/5 days left/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Next month" }));
    await waitFor(() => expect(fixture.deadlines.mock.calls.length).toBeGreaterThan(1));
    fireEvent.change(await screen.findByLabelText("Reminder days before submission"), { target: { value: "4, 0" } });
    fireEvent.click(screen.getByRole("button", { name: "Save notification settings" }));
    expect(await screen.findByText("Notification settings saved.")).toBeInTheDocument();
    expect(fixture.updateNotificationPreferences).toHaveBeenCalledWith("customer-token", { reminder_days: [4, 0], match_threshold: 60 });
  });

  it("marks a notification read and refreshes the unread filter", async () => {
    fixture.notifications.mockResolvedValue({ ...page([{ id, tender_id: id, title: "Corrigendum published", body: "View the latest version.",
      kind: "corrigendum", created_at: "2026-12-21T09:00:00Z", is_read: false }]), unread: 1 });
    fixture.readNotification.mockImplementation(async () => { fixture.notifications.mockResolvedValue({ ...page([]), unread: 0 }); });
    open("/notifications");
    fireEvent.click(screen.getByLabelText("Unread only"));
    fireEvent.click(await screen.findByRole("button", { name: "Mark as read" }));
    expect(await screen.findByText("0 unread")).toBeInTheDocument();
    expect(fixture.readNotification).toHaveBeenCalledWith("customer-token", id);
    expect(fixture.notifications.mock.lastCall?.slice(0, 3)).toEqual(["customer-token", 1, true]);
  });
});
