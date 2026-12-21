import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { ThemeProvider } from "@/context/ThemeContext";
import { RecommendedTendersPage } from "@/pages/customer/RecommendedTendersPage";
import { TenderDetailsPage } from "@/pages/customer/TenderDetailsPage";

const mocks = vi.hoisted(() => ({
  recommendations: vi.fn(),
  tenderMatch: vi.fn(),
  authorized: <T,>(request: (token: string) => Promise<T>) => request("owner-token"),
}));

vi.mock("@/context/AuthContext", () => ({
  useAuth: () => ({
    authorized: mocks.authorized,
    user: { full_name: "Test Customer", role: "customer" },
    logout: vi.fn(),
  }),
}));
vi.mock("@/lib/api", () => ({ api: { recommendations: mocks.recommendations, tenderMatch: mocks.tenderMatch } }));

describe("customer tender matching", () => {
  it("applies API filters and opens the evidence for the selected live tender", async () => {
    const id = "0123456789abcdef01234567";
    const item = {
      tender: {
        id, external_id: "CASE-1", title: "Fire systems procurement",
        source_url: "https://example.test/notice.pdf", source_portal: "example",
        issuing_organization: "Tender Agency", location: "Pune", document_urls: [],
        active: true, deadline_unresolved: false, submission_date: "2026-12-31", submission_deadline: null,
      },
      match: {
        eligibility: {
          status: "does_not_meet_requirements", eligibility_concerns: ["Minimum turnover"], missing_requirements: [],
          checks: [{
            key: "minimum_turnover", label: "Minimum turnover", status: "does_not_meet_requirements",
            reason: "The value declared in the profile is below the tender minimum.",
            evidence: [{ source_url: "https://example.test/notice.pdf", document_ref: "doc",
                         page_number: 2, excerpt: "Minimum annual turnover INR 500000." }],
          }],
        },
        relevance: {
          score: 95, meaning: "Weighted profile relevance. It does not estimate the likelihood of winning.",
          reasons: ["Product or service keywords overlap with the tender."], matching_capabilities: [],
          breakdown: [{ key: "technical", weight: 20, points: 15, reason: "Technical keywords overlap." }],
        },
      },
    };
    mocks.recommendations.mockResolvedValue({
      items: [item], candidate_count: 1, candidate_window_limited: false, profile_required: false,
    });
    mocks.tenderMatch.mockResolvedValue({ ...item, profile_required: false });

    render(<ThemeProvider><MemoryRouter initialEntries={["/recommended"]}><Routes>
      <Route path="/recommended" element={<RecommendedTendersPage />} />
      <Route path="/tenders/:id" element={<TenderDetailsPage />} />
    </Routes></MemoryRouter></ThemeProvider>);

    expect(await screen.findByText("95/100 relevance")).toBeInTheDocument();
    expect(screen.getByText("Does not meet requirements", { selector: "span" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Minimum relevance"), { target: { value: "75" } });
    fireEvent.change(screen.getByLabelText("Eligibility"), { target: { value: "does_not_meet_requirements" } });
    await waitFor(() => {
      const [token, filters] = mocks.recommendations.mock.lastCall!;
      expect(token).toBe("owner-token");
      expect(filters.get("min_score")).toBe("75");
      expect(filters.get("eligibility")).toBe("does_not_meet_requirements");
    });
    fireEvent.click(await screen.findByRole("link", { name: "View match explanation" }));
    expect(await screen.findByText("Mandatory eligibility")).toBeInTheDocument();
    expect(mocks.tenderMatch.mock.lastCall?.slice(0, 2)).toEqual(["owner-token", id]);
    fireEvent.click(screen.getByText("Source evidence"));
    expect(screen.getByRole("link", { name: "Page 2" })).toHaveAttribute("href", "https://example.test/notice.pdf#page=2");
    expect(screen.getByText("Technical capability")).toBeInTheDocument();
  });
});
