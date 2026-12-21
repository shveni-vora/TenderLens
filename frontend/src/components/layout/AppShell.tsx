import React, { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import {
  Bell,
  BookmarkCheck,
  Building2,
  CalendarClock,
  ChevronLeft,
  ChevronRight,
  Compass,
  Database,
  FileCheck2,
  FileSearch,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  ScrollText,
  Settings,
  ShieldCheck,
  Sparkles,
  Sun,
  Users,
  Workflow,
  X,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/context/AuthContext";
import { useTheme } from "@/context/ThemeContext";
import { cn } from "@/lib/utils";

interface NavItem {
  label: string;
  to: string;
  icon: React.ComponentType<{ className?: string }>;
}

const CUSTOMER_NAV: NavItem[] = [
  { label: "Overview", to: "/dashboard", icon: LayoutDashboard },
  { label: "Discover Tenders", to: "/tenders", icon: Compass },
  { label: "Recommended", to: "/recommended", icon: Sparkles },
  { label: "AI Analysis", to: "/analysis", icon: FileSearch },
  { label: "Shortlisted", to: "/shortlisted", icon: BookmarkCheck },
  { label: "Deadline Calendar", to: "/deadlines", icon: CalendarClock },
  { label: "Business Profile", to: "/profile", icon: Building2 },
  { label: "Notifications", to: "/notifications", icon: Bell },
  { label: "Settings", to: "/settings", icon: Settings },
];

const ADMIN_NAV: NavItem[] = [
  { label: "Admin Overview", to: "/admin", icon: ShieldCheck },
  { label: "Tender Management", to: "/admin/tenders", icon: FileText },
  { label: "Data Sources", to: "/admin/sources", icon: Database },
  { label: "Doc Processing", to: "/admin/processing", icon: Workflow },
  { label: "Extraction Validation", to: "/admin/validation", icon: FileCheck2 },
  { label: "Scheduled Jobs", to: "/admin/jobs", icon: Compass },
  { label: "User Management", to: "/admin/users", icon: Users },
  { label: "System Logs", to: "/admin/logs", icon: ScrollText },
  { label: "Settings", to: "/admin/settings", icon: Settings },
];

interface AppShellProps {
  mode: "customer" | "admin";
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}

export function AppShell({ mode, title, subtitle, children }: AppShellProps) {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const location = useLocation();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const [signOutError, setSignOutError] = useState<string | null>(null);

  async function signOut() {
    setSigningOut(true);
    setSignOutError(null);
    try {
      await logout();
    } catch {
      setSignOutError("Could not sign out. Please try again.");
    } finally {
      setSigningOut(false);
    }
  }

  const renderSignOut = (showLabel: boolean) => (
    <>
      <button
        type="button"
        onClick={() => void signOut()}
        disabled={signingOut}
        aria-label="Sign out"
        className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-slate-300 hover:bg-slate-800 hover:text-white"
      >
        <LogOut className="h-4 w-4 shrink-0" />
        {showLabel && <span>{signingOut ? "Signing out…" : "Sign out"}</span>}
      </button>
      {signOutError && <p role="alert" className="mt-2 text-xs text-red-300">{signOutError}</p>}
    </>
  );

  const navItems = mode === "admin" ? ADMIN_NAV : CUSTOMER_NAV;

  const renderLinks = () =>
    navItems.map((item) => {
      const Icon = item.icon;
      const active = location.pathname === item.to;
      return (
        <Link
          key={item.to}
          to={item.to}
          onClick={() => setMobileOpen(false)}
          className={cn(
            "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
            active
              ? "bg-teal-600 text-white"
              : "text-slate-300 hover:bg-slate-800 hover:text-white"
          )}
          title={collapsed ? item.label : undefined}
        >
          <Icon className="h-4 w-4 shrink-0" />
          {!collapsed && <span className="truncate">{item.label}</span>}
        </Link>
      );
    });

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      {/* Desktop Sidebar */}
      <aside
        className={cn(
          "hidden flex-col border-r border-slate-800 bg-slate-900 text-slate-100 transition-all duration-200 md:flex",
          collapsed ? "w-16" : "w-64"
        )}
      >
        <div className="flex h-16 items-center justify-between border-b border-slate-800 px-4">
          {!collapsed && (
            <Link to={mode === "admin" ? "/admin" : "/dashboard"} className="flex items-center gap-2">
              <FileSearch className="h-5 w-5 text-teal-400" />
              <span className="text-base font-bold tracking-tight text-white">TenderLens</span>
            </Link>
          )}
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            className="rounded-md p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
            aria-label="Toggle sidebar"
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto p-3">{renderLinks()}</nav>

        <div className="border-t border-slate-800 p-3">
          {!collapsed && (
            <div className="mb-2 rounded-lg bg-slate-800/70 px-3 py-2 text-xs">
              <p className="truncate font-medium text-white">{user?.full_name || "Workspace User"}</p>
              <p className="truncate text-slate-400">{user?.email}</p>
            </div>
          )}
          {renderSignOut(!collapsed)}
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <div className="fixed inset-0 bg-slate-950/60" onClick={() => setMobileOpen(false)} />
          <aside className="relative z-10 flex w-64 flex-col bg-slate-900 text-slate-100">
            <div className="flex h-16 items-center justify-between border-b border-slate-800 px-4">
              <span className="flex items-center gap-2 font-bold text-white">
                <FileSearch className="h-5 w-5 text-teal-400" />
                TenderLens
              </span>
              <button type="button" onClick={() => setMobileOpen(false)} aria-label="Close menu">
                <X className="h-5 w-5 text-slate-400" />
              </button>
            </div>
            <nav className="flex-1 space-y-1 overflow-y-auto p-3">{renderLinks()}</nav>
            <div className="border-t border-slate-800 p-3">{renderSignOut(true)}</div>
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-16 items-center justify-between border-b border-slate-200 bg-white px-4 sm:px-6 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="rounded-md p-1.5 text-slate-600 hover:bg-slate-100 md:hidden dark:text-slate-300 dark:hover:bg-slate-800"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-lg font-semibold text-slate-900 dark:text-white">{title}</h1>
                <Badge variant={mode === "admin" ? "teal" : "navy"}>
                  {mode === "admin" ? "Admin Console" : "Customer Portal"}
                </Badge>
              </div>
              {subtitle && (
                <p className="hidden text-xs text-slate-500 sm:block dark:text-slate-400">{subtitle}</p>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={toggleTheme}
              aria-label="Toggle color theme"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </Button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
}
