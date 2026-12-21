import { BookmarkCheck, Compass, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { Card, CardContent } from "@/components/ui/card";
import { useAuth } from "@/context/AuthContext";
import { DashboardDeadlines } from "@/pages/customer/DeadlineCalendarPage";

const links = [
  { label: "Discover tenders", to: "/tenders", icon: Compass },
  { label: "Business recommendations", to: "/recommended", icon: Sparkles },
  { label: "Shortlisted tenders", to: "/shortlisted", icon: BookmarkCheck },
];

export function CustomerDashboardPage() {
  const { user } = useAuth();
  return <AppShell mode="customer" title="Overview Dashboard" subtitle={"Welcome back, " + (user?.company_name || user?.full_name || "Partner")}>
    <div className="space-y-5">
      <div className="grid gap-3 sm:grid-cols-3">
        {links.map(({ label, to, icon: Icon }) => <Card key={to}><CardContent className="pt-6">
          <Link to={to} className="flex items-center gap-2 font-medium underline">
            <Icon className="h-5 w-5 text-teal-600" aria-hidden />{label}
          </Link>
        </CardContent></Card>)}
      </div>
      <DashboardDeadlines />
    </div>
  </AppShell>;
}
