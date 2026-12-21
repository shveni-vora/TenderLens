import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/context/AuthContext";

export function AdminUsersPage() {
  const { user } = useAuth();

  return (
    <AppShell mode="admin" title="User Management" subtitle="Customer & administrator accounts">
      <Card className="dark:border-slate-800 dark:bg-slate-900">
        <CardHeader>
          <CardTitle>Active Session Account</CardTitle>
          <CardDescription>Full user-listing endpoint will connect in Phase 4.</CardDescription>
        </CardHeader>
        <CardContent className="flex items-center justify-between text-sm">
          <div>
            <p className="font-medium">{user?.full_name}</p>
            <p className="text-xs text-slate-500">{user?.email}</p>
          </div>
          <Badge variant="teal">{user?.role}</Badge>
        </CardContent>
      </Card>
    </AppShell>
  );
}
