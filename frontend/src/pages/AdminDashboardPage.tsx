import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/context/AuthContext";
import { api, type AdminOverview } from "@/lib/api";

const PIPELINE_METRICS = [
  { stage: "Collected", count: 12 },
  { stage: "PDF Parsed", count: 10 },
  { stage: "Extracted", count: 9 },
  { stage: "Validated", count: 7 },
];

export function AdminDashboardPage() {
  const { authorized } = useAuth();
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    authorized(api.adminOverview)
      .then((data) => {
        setOverview(data);
        setError(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load overview"))
      .finally(() => setLoading(false));
  }, [authorized]);

  return (
    <AppShell
      mode="admin"
      title="Admin Overview"
      subtitle="Platform operations, source health, and MongoDB metrics"
    >
      <div className="space-y-6">
        {error && <ErrorState message={error} />}

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {loading ? (
            Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-28 w-full" />)
          ) : (
            <>
              <Card className="dark:border-slate-800 dark:bg-slate-900">
                <CardHeader>
                  <CardDescription>Registered Users</CardDescription>
                  <CardTitle className="text-2xl">{overview?.users_count ?? "—"}</CardTitle>
                </CardHeader>
              </Card>
              <Card className="dark:border-slate-800 dark:bg-slate-900">
                <CardHeader>
                  <CardDescription>Total Tenders</CardDescription>
                  <CardTitle className="text-2xl">{overview?.tenders_count ?? "—"}</CardTitle>
                </CardHeader>
              </Card>
              <Card className="dark:border-slate-800 dark:bg-slate-900">
                <CardHeader>
                  <CardDescription>Demo Tenders</CardDescription>
                  <CardTitle className="text-2xl">{overview?.demo_tenders_count ?? "—"}</CardTitle>
                </CardHeader>
              </Card>
              <Card className="dark:border-slate-800 dark:bg-slate-900">
                <CardHeader>
                  <CardDescription>Ingestion Jobs</CardDescription>
                  <CardTitle className="text-2xl">{overview?.ingestion_jobs_count ?? "—"}</CardTitle>
                </CardHeader>
              </Card>
            </>
          )}
        </div>

        <Card className="dark:border-slate-800 dark:bg-slate-900">
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Pipeline Throughput (Demo)</CardTitle>
              <CardDescription>Document processing & validation funnel</CardDescription>
            </div>
            <Badge variant="demo">DEMO</Badge>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={PIPELINE_METRICS}>
                <CartesianGrid strokeDasharray="3 3" stroke="#cbd5e1" opacity={0.4} />
                <XAxis dataKey="stage" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#0f172a" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
