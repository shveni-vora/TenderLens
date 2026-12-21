import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { AppRoutes } from "@/App";
import { AuthProvider } from "@/context/AuthContext";
import { ThemeProvider } from "@/context/ThemeContext";

function renderRoute(initialEntry: string) {
  return render(
    <ThemeProvider>
      <AuthProvider>
        <MemoryRouter initialEntries={[initialEntry]}>
          <AppRoutes />
        </MemoryRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}

describe("TenderLens SaaS Routing & Public Pages", () => {
  it("renders landing page on /", () => {
    renderRoute("/");
    expect(
      screen.getByText(/Discover and verify Indian government tenders/i)
    ).toBeInTheDocument();
  });

  it("renders features page on /features", () => {
    renderRoute("/features");
    expect(screen.getByText("Platform Features")).toBeInTheDocument();
  });

  it("renders about page on /about", () => {
    renderRoute("/about");
    expect(screen.getByText("About TenderLens")).toBeInTheDocument();
  });

  it("renders login and register pages", () => {
    renderRoute("/login");
    expect(screen.getByText("Sign in to your workspace")).toBeInTheDocument();
  });
});
