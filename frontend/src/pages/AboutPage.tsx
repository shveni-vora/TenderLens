import { PublicLayout } from "@/components/layout/PublicLayout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export function AboutPage() {
  return (
    <PublicLayout>
      <section className="mx-auto max-w-4xl space-y-6 px-6 py-16">
        <h1 className="text-3xl font-bold tracking-tight text-slate-900 dark:text-white">
          About TenderLens
        </h1>
        <p className="text-base leading-relaxed text-slate-600 dark:text-slate-300">
          TenderLens was designed to solve a practical bottleneck for Indian MSMEs, contractors,
          manufacturers, and service providers: government procurement is spread across GeM, CPPP,
          and dozens of state e-procurement portals, and critical eligibility clauses are buried in
          lengthy PDFs.
        </p>

        <div className="grid gap-6 md:grid-cols-2">
          <Card className="dark:border-slate-800 dark:bg-slate-900">
            <CardHeader>
              <CardTitle>Evidence Over Guesswork</CardTitle>
            </CardHeader>
            <CardContent className="text-sm text-slate-600 dark:text-slate-300">
              Instead of unverified summaries, TenderLens preserves the exact document reference,
              source URL, and page number for every extracted financial or eligibility requirement.
            </CardContent>
          </Card>

          <Card className="dark:border-slate-800 dark:bg-slate-900">
            <CardHeader>
              <CardTitle>Honest Data Provenance</CardTitle>
            </CardHeader>
            <CardContent className="text-sm text-slate-600 dark:text-slate-300">
              Demonstration fixtures are always explicitly badged as DEMO, and missing or
              conflicting corrigendum fields are surfaced transparently for human verification.
            </CardContent>
          </Card>
        </div>
      </section>
    </PublicLayout>
  );
}
