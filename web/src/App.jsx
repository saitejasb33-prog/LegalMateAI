import React from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { AuthPage } from "./pages/AuthPages";
import { ChatbotPage } from "./pages/ChatbotPage";
import { ConsumerRightsPage } from "./pages/ConsumerRightsPage";
import { DashboardPage } from "./pages/DashboardPage";
import { DocumentLibraryPage } from "./pages/DocumentLibraryPage";
import { HomePage } from "./pages/HomePage";
import { LegalDomainPortalPage } from "./pages/LegalDomainPortalPage";
import { ProfilePage } from "./pages/ProfilePage";
import { SettingsPage } from "./pages/SettingsPage";

function ProtectedRoute({ children }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#070B18] text-white">
        <div className="inline-flex items-center gap-2 text-sm">
          <Loader2 className="w-5 h-5 animate-spin text-[#00F0FF]" />
          <span>Loading LegalMateAI workspace...</span>
        </div>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" state={{ from: location.pathname + location.search }} replace />;
  }
  return children;
}

function AppRoutes() {
  return (
    <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/login" element={<AuthPage mode="login" />} />
        <Route path="/signup" element={<AuthPage mode="signup" />} />
        <Route path="/consumer-rights" element={<ConsumerRightsPage />} />

        <Route
          path="/tenant-rights"
          element={
            <ProtectedRoute>
              <LegalDomainPortalPage category="tenant_rental" />
            </ProtectedRoute>
          }
        />
        <Route
          path="/student-grievances"
          element={
            <ProtectedRoute>
              <LegalDomainPortalPage category="student_grievance" />
            </ProtectedRoute>
          }
        />
        <Route
          path="/workplace-leave"
          element={
            <ProtectedRoute>
              <LegalDomainPortalPage category="workplace_leave" />
            </ProtectedRoute>
          }
        />

        <Route
          path="/dashboard"
          element={
            <ProtectedRoute>
              <DashboardPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/chat"
          element={
            <ProtectedRoute>
              <ChatbotPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/library"
          element={
            <ProtectedRoute>
              <DocumentLibraryPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/profile"
          element={
            <ProtectedRoute>
              <ProfilePage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/settings"
          element={
            <ProtectedRoute>
              <SettingsPage />
            </ProtectedRoute>
          }
        />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </AuthProvider>
  );
}
