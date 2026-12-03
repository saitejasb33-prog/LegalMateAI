import React, { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Bell, Moon, Scale, Search, Sparkles, Sun, X } from "lucide-react";
import { BrandLogo } from "./AmbientVisuals";
import { FloatingNav } from "./FloatingNav";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../lib/api";

export function WorkspaceShell({ children }) {
  const { user, preferences, updatePreferences, meta } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const [searchTerm, setSearchTerm] = useState("");
  const [notifOpen, setNotifOpen] = useState(false);
  const [statusData, setStatusData] = useState(null);

  useEffect(() => {
    let active = true;
    apiFetch("/api/dashboard")
      .then((d) => {
        if (active) setStatusData(d);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [location.pathname]);

  const handleQuickSearch = (e) => {
    e.preventDefault();
    if (!searchTerm.trim()) return;
    navigate(`/chat?q=${encodeURIComponent(searchTerm.trim())}`);
    setSearchTerm("");
  };

  const initials = (user?.full_name || "U")
    .split(" ")
    .map((p) => p[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  return (
    <div className="min-h-screen flex flex-col bg-[#F4F7FF] dark:bg-[#070B18] text-[#070B18] dark:text-white relative">
      {/* Sleek Full-Width Top Navigation Bar (Zero Left Sidebar) */}
      <header className="sticky top-0 z-30 h-16 bg-white/85 dark:bg-[#090D1B]/85 backdrop-blur-xl border-b border-slate-200/80 dark:border-[#246BFD]/20 px-4 sm:px-6 lg:px-8 flex items-center justify-between gap-3">
        <div className="flex items-center gap-4 min-w-0">
          <Link to="/dashboard" className="shrink-0">
            <BrandLogo size={36} darkText />
          </Link>

          <form onSubmit={handleQuickSearch} className="hidden md:flex items-center relative w-72 lg:w-96">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 pointer-events-none" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Ask LegalMateAI anything..."
              className="w-full pl-10 pr-4 py-1.5 text-sm rounded-xl bg-slate-100/90 dark:bg-[#070B18] border border-slate-200 dark:border-[#246BFD]/25 focus:border-[#00F0FF] focus:outline-none transition-colors"
            />
          </form>
        </div>

        <div className="flex items-center gap-2 sm:gap-3">
          {statusData && (
            <div className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-semibold bg-[#090D1B]/5 dark:bg-[#246BFD]/15 border border-slate-200 dark:border-[#00F0FF]/25 text-slate-700 dark:text-[#94A8C7]">
              <Sparkles className="w-3 h-3 text-[#00F0FF]" />
              <span className="capitalize">{statusData.active_provider_mode}</span>
            </div>
          )}

          <button
            type="button"
            onClick={() =>
              updatePreferences({ theme: preferences.theme === "dark" ? "light" : "dark" })
            }
            aria-label="Toggle light or dark theme"
            className="btn-glossy-surface p-2 rounded-xl"
          >
            {preferences.theme === "dark" ? (
              <Sun className="w-4 h-4 text-[#00F0FF]" />
            ) : (
              <Moon className="w-4 h-4 text-[#246BFD]" />
            )}
          </button>

          {/* Notifications Popover */}
          <div className="relative">
            <button
              type="button"
              onClick={() => setNotifOpen((v) => !v)}
              aria-label="System notifications"
              className="btn-glossy-surface p-2 rounded-xl relative"
            >
              <Bell className="w-4 h-4" />
              <span className="absolute top-1.5 right-1.5 w-2 h-2 rounded-full bg-[#00F0FF]" />
            </button>
            {notifOpen && (
              <div className="absolute right-0 mt-2 w-72 rounded-2xl bg-white dark:bg-[#090D1B] border border-slate-200 dark:border-[#00F0FF]/30 shadow-2xl p-4 z-50 text-xs space-y-2.5">
                <div className="font-semibold text-sm flex items-center justify-between">
                  <span>System Status</span>
                  <button
                    type="button"
                    onClick={() => setNotifOpen(false)}
                    className="text-slate-400 hover:text-white"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>
                {statusData ? (
                  <>
                    <div className="p-2.5 rounded-xl bg-slate-50 dark:bg-white/5 border border-slate-200/70 dark:border-white/10">
                      <div className="font-medium">
                        Gemini: {statusData.providers?.gemini?.available ? "Connected" : "Not configured"}
                      </div>
                      <div className="text-slate-500 dark:text-[#94A8C7] mt-0.5">
                        {statusData.providers?.gemini?.message}
                      </div>
                    </div>
                    <div className="p-2.5 rounded-xl bg-slate-50 dark:bg-white/5 border border-slate-200/70 dark:border-white/10">
                      <div className="font-medium">
                        Ollama: {statusData.providers?.ollama?.available ? "Connected" : "Offline"}
                      </div>
                      <div className="text-slate-500 dark:text-[#94A8C7] mt-0.5">
                        {statusData.providers?.ollama?.message}
                      </div>
                    </div>
                    <div className="text-slate-500 dark:text-[#94A8C7]">
                      Indexed PDFs: <strong>{statusData.total_documents}</strong>
                    </div>
                  </>
                ) : (
                  <div className="text-slate-500">Checking provider status...</div>
                )}
              </div>
            )}
          </div>

          <Link
            to="/profile"
            className="btn-glossy-surface flex items-center gap-2.5 pl-1.5 pr-3 py-1 rounded-xl"
          >
            {user?.avatar_url ? (
              <img
                src={user.avatar_url}
                alt={user.full_name}
                className="w-7 h-7 rounded-lg object-cover"
              />
            ) : (
              <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-[#246BFD] to-[#8157FF] text-white text-xs font-bold flex items-center justify-center shadow-[0_0_12px_rgba(0,240,255,0.4)]">
                {initials}
              </div>
            )}
            <span className="hidden sm:inline text-sm font-semibold truncate max-w-[120px]">
              {user?.full_name}
            </span>
          </Link>
        </div>
      </header>

      {/* Legal Disclaimer Ribbon */}
      <div className="bg-[#EEF3FF] dark:bg-[#090D1B] border-b border-[#246BFD]/15 dark:border-[#00F0FF]/15 px-4 sm:px-6 lg:px-8 py-2 text-xs text-slate-600 dark:text-[#94A8C7] flex items-center gap-2">
        <Scale className="w-3.5 h-3.5 text-[#246BFD] dark:text-[#00F0FF] shrink-0" />
        <span>{meta.disclaimer}</span>
      </div>

      {/* Full-Width Content Workspace (bottom padding keeps content clear of bottom-right floating menu) */}
      <main className="flex-1 px-4 sm:px-6 lg:px-8 pt-5 pb-24 max-w-7xl w-full mx-auto">
        {children}
      </main>

      {/* Bottom-Right Floating Navigation */}
      <FloatingNav />
    </div>
  );
}
