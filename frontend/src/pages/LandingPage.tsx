import { ArrowRight, CheckCircle2, FileCheck2, FileSearch, ShieldCheck, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";
import { PublicLayout } from "@/components/layout/PublicLayout";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export function LandingPage() {
  return (
    <PublicLayout>
      <section className="mx-auto max-w-6xl px-6 py-16 md:py-24">
        <div className="max-w-3xl space-y-6">
          <Badge variant="teal">Built for Indian MSMEs, Contractors & Suppliers</Badge>
          <h1 className="text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl dark:text-white">
            Discover and verify Indian government tenders with page-level evidence.
          </h1>
          <p className="text-lg text-slate-600 dark:text-slate-300">
            TenderLens turns lengthy NITs, BoQs, and GeM bids into structured financial, eligibility,
            and deadline intelligence—backed by exact document citations so your team never misses a
            disqualifying clause.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <Link to="/register">
              <Button size="lg" className="bg-teal-600 text-white hover:bg-teal-700">
                Create Business Account
                <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
            <Link to="/features">
              <Button size="lg" variant="outline">
                Explore Features
              </Button>
            </Link>
          </div>
        </div>

        <div className="mt-16 grid gap-6 md:grid-cols-3">
          <Card className="dark:border-slate-800 dark:bg-slate-900">
            <CardHeader>
              <FileCheck2 className="mb-2 h-6 w-6 text-teal-600" />
              <CardTitle>Page-Level Source Evidence</CardTitle>
            </CardHeader>
            <CardContent className="text-sm text-slate-600 dark:text-slate-300">
              Every extracted EMD, tender value, turnover criterion, and deadline links directly to
              its source document and page number.
            </CardContent>
          </Card>

          <Card className="dark:border-slate-800 dark:bg-slate-900">
            <CardHeader>
              <Sparkles className="mb-2 h-6 w-6 text-teal-600" />
              <CardTitle>Capability & Eligibility Matching</CardTitle>
            </CardHeader>
            <CardContent className="text-sm text-slate-600 dark:text-slate-300">
              Match tenders against your company’s products, services, certifications, and target
              states—without opaque black-box scoring.
            </CardContent>
          </Card>

          <Card className="dark:border-slate-800 dark:bg-slate-900">
            <CardHeader>
              <ShieldCheck className="mb-2 h-6 w-6 text-teal-600" />
              <CardTitle>Compliance-First Architecture</CardTitle>
            </CardHeader>
            <CardContent className="text-sm text-slate-600 dark:text-slate-300">
              Respects GeM, CPPP, and state portal rules while supporting fast PDF uploads for
              CAPTCHA-gated procurement portals.
            </CardContent>
          </Card>
        </div>

        <div className="mt-12 rounded-xl border border-slate-200 bg-slate-50 p-6 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
            <div className="space-y-1">
              <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900 dark:text-white">
                <FileSearch className="h-5 w-5 text-teal-600" />
                Zero-Bloat Enterprise SaaS Workflow
              </h2>
              <p className="text-sm text-slate-600 dark:text-slate-300">
                Separate Customer and Administrative portals with Argon2 + JWT security.
              </p>
            </div>
            <div className="flex flex-wrap gap-4 text-xs text-slate-600 dark:text-slate-300">
              <span className="flex items-center gap-1"><CheckCircle2 className="h-4 w-4 text-teal-600" /> GeM & CPPP Ready</span>
              <span className="flex items-center gap-1"><CheckCircle2 className="h-4 w-4 text-teal-600" /> Shortlist & Deadlines</span>
              <span className="flex items-center gap-1"><CheckCircle2 className="h-4 w-4 text-teal-600" /> Open-Source Stack</span>
            </div>
          </div>
        </div>
      </section>
    </PublicLayout>
  );
}
