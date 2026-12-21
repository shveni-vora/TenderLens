import { BookmarkCheck, Building2, CalendarClock, FileSearch, Filter, ShieldCheck } from "lucide-react";
import { PublicLayout } from "@/components/layout/PublicLayout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

const FEATURES = [
  {
    icon: FileSearch,
    title: "Page-Cited PDF Extraction",
    desc: "Extracts Tender Value, EMD, Deadlines, Eligibility, Specs, Payment Terms, and Certifications with exact page numbers.",
  },
  {
    icon: Filter,
    title: "Multi-Facet Discovery",
    desc: "Filter tenders by industry category, state/location, data source, and submission window.",
  },
  {
    icon: Building2,
    title: "Business Capability Matching",
    desc: "Compare tender requirements against your company profile, turnover, and certifications.",
  },
  {
    icon: BookmarkCheck,
    title: "Shortlist & Bid Pipeline",
    desc: "Save high-fit tenders and track internal evaluation status in one workspace.",
  },
  {
    icon: CalendarClock,
    title: "Deadline Calendar & Alerts",
    desc: "Stay ahead of pre-bid meetings, EMD deadlines, and final submission dates.",
  },
  {
    icon: ShieldCheck,
    title: "Administrative Governance",
    desc: "Dedicated Admin Console for source health, collection jobs, extraction validation, and audit logs.",
  },
];

export function FeaturesPage() {
  return (
    <PublicLayout>
      <section className="mx-auto max-w-6xl space-y-10 px-6 py-16">
        <div className="max-w-2xl space-y-3">
          <h1 className="text-3xl font-bold tracking-tight text-slate-900 dark:text-white">
            Platform Features
          </h1>
          <p className="text-base text-slate-600 dark:text-slate-300">
            Built on a lightweight, open-source Python & React architecture engineered for speed,
            transparency, and reliability.
          </p>
        </div>

        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((f) => {
            const Icon = f.icon;
            return (
              <Card key={f.title} className="dark:border-slate-800 dark:bg-slate-900">
                <CardHeader>
                  <Icon className="mb-2 h-5 w-5 text-teal-600" />
                  <CardTitle className="text-base">{f.title}</CardTitle>
                </CardHeader>
                <CardContent className="text-sm text-slate-600 dark:text-slate-300">
                  {f.desc}
                </CardContent>
              </Card>
            );
          })}
        </div>
      </section>
    </PublicLayout>
  );
}
