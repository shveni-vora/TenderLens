import { AppShell } from "@/components/layout/AppShell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useTheme } from "@/context/ThemeContext";

export function AdminSettingsPage() {
  const { theme, toggleTheme } = useTheme();

  return (
    <AppShell mode="admin" title="Admin Settings" subtitle="Platform governance & appearance">
      <Card className="max-w-2xl dark:border-slate-800 dark:bg-slate-900">
        <CardHeader>
          <CardTitle>Console Appearance</CardTitle>
          <CardDescription>Toggle light or dark mode for the Admin Console.</CardDescription>
        </CardHeader>
        <CardContent className="flex items-center justify-between">
          <span className="text-sm">Theme: <strong className="capitalize">{theme}</strong></span>
          <Button variant="outline" size="sm" onClick={toggleTheme}>Toggle Theme</Button>
        </CardContent>
      </Card>
    </AppShell>
  );
}
