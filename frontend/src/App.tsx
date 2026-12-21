import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import { AuthProvider } from "@/context/AuthContext";
import { ThemeProvider } from "@/context/ThemeContext";
import { AboutPage } from "@/pages/AboutPage";
import { AdminDashboardPage } from "@/pages/AdminDashboardPage";
import { AdminJobsPage } from "@/pages/admin/AdminJobsPage";
import { AdminLogsPage } from "@/pages/admin/AdminLogsPage";
import { AdminProcessingPage } from "@/pages/admin/AdminProcessingPage";
import { AdminSettingsPage } from "@/pages/admin/AdminSettingsPage";
import { AdminSourcesPage } from "@/pages/admin/AdminSourcesPage";
import { AdminTendersPage } from "@/pages/admin/AdminTendersPage";
import { AdminUsersPage } from "@/pages/admin/AdminUsersPage";
import { AdminValidationPage } from "@/pages/admin/AdminValidationPage";
import { CustomerDashboardPage } from "@/pages/CustomerDashboardPage";
import { AiAnalysisPage } from "@/pages/customer/AiAnalysisPage";
import { BusinessProfilePage } from "@/pages/customer/BusinessProfilePage";
import { CustomerSettingsPage } from "@/pages/customer/CustomerSettingsPage";
import { DeadlineCalendarPage } from "@/pages/customer/DeadlineCalendarPage";
import { DiscoverTendersPage } from "@/pages/customer/DiscoverTendersPage";
import { NotificationsPage } from "@/pages/customer/NotificationsPage";
import { RecommendedTendersPage } from "@/pages/customer/RecommendedTendersPage";
import { ShortlistedTendersPage } from "@/pages/customer/ShortlistedTendersPage";
import { TenderDetailsPage } from "@/pages/customer/TenderDetailsPage";
import { FeaturesPage } from "@/pages/FeaturesPage";
import { LandingPage } from "@/pages/LandingPage";
import { LoginPage } from "@/pages/LoginPage";
import { RegisterPage } from "@/pages/RegisterPage";

export function AppRoutes() {
  return (
    <Routes>
      {/* Public Pages (5) */}
      <Route path="/" element={<LandingPage />} />
      <Route path="/about" element={<AboutPage />} />
      <Route path="/features" element={<FeaturesPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      {/* Customer Portal Pages (10) */}
      <Route element={<ProtectedRoute allowedRoles={["customer"]} />}>
        <Route path="/dashboard" element={<CustomerDashboardPage />} />
        <Route path="/tenders" element={<DiscoverTendersPage />} />
        <Route path="/tenders/:id" element={<TenderDetailsPage />} />
        <Route path="/analysis" element={<AiAnalysisPage />} />
        <Route path="/recommended" element={<RecommendedTendersPage />} />
        <Route path="/shortlisted" element={<ShortlistedTendersPage />} />
        <Route path="/deadlines" element={<DeadlineCalendarPage />} />
        <Route path="/notifications" element={<NotificationsPage />} />
        <Route path="/settings" element={<CustomerSettingsPage />} />
      </Route>
      <Route element={<ProtectedRoute allowedRoles={["customer"]} />}>
        <Route path="/profile" element={<BusinessProfilePage />} />
      </Route>

      {/* Administrative Portal Pages (9) */}
      <Route element={<ProtectedRoute allowedRoles={["admin"]} />}>
        <Route path="/admin" element={<AdminDashboardPage />} />
        <Route path="/admin/tenders" element={<AdminTendersPage />} />
        <Route path="/admin/sources" element={<AdminSourcesPage />} />
        <Route path="/admin/processing" element={<AdminProcessingPage />} />
        <Route path="/admin/validation" element={<AdminValidationPage />} />
        <Route path="/admin/jobs" element={<AdminJobsPage />} />
        <Route path="/admin/users" element={<AdminUsersPage />} />
        <Route path="/admin/logs" element={<AdminLogsPage />} />
        <Route path="/admin/settings" element={<AdminSettingsPage />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          <AppRoutes />
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}
