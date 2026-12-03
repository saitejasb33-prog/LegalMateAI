import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import {
  ArrowRight,
  BarChart3,
  BookOpen,
  Briefcase,
  Cpu,
  FileText,
  FolderOpen,
  GraduationCap,
  Home,
  MessageSquarePlus,
  MessageSquareText,
  Settings,
  ShoppingBag,
  Sparkles,
} from "lucide-react";
import { WorkspaceShell } from "../components/WorkspaceShell";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../lib/api";

const DOMAIN_META = [
  { key: "consumer_protection", label: "Consumer Rights", icon: ShoppingBag, to: "/consumer-rights" },
  { key: "tenant_rental", label: "Tenant Rights", icon: Home, to: "/tenant-rights" },
  { key: "student_grievance", label: "Student Grievances", icon: GraduationCap, to: "/student-grievances" },
  { key: "workplace_leave", label: "Workplace Leave", icon: Briefcase, to: "/workplace-leave" },
];

export function DashboardPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    apiFetch("/api/dashboard")
      .then((res) => {
        if (active) setData(res);
      })
      .catch((err) => {
        if (active) setError(err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const quickActions = [
    {
      label: "Start a New Chat",
      desc: "Open a clean AI conversation",
      icon: MessageSquarePlus,
      onClick: () => navigate("/chat?new=1"),
      primary: true,
    },
    {
      label: "Explore Consumer Rights",
      desc: "Read rights & verified clauses",
      icon: BookOpen,
      onClick: () => navigate("/consumer-rights"),
    },
    {
      label: "Ask a Legal Question",
      desc: "Query uploaded legal PDFs",
      icon: Sparkles,
      onClick: () => navigate("/chat?domain=consumer_protection"),
    },
    {
      label: "View Documents",
      desc: "Manage PDFs & clause index",
      icon: FolderOpen,
      onClick: () => navigate("/library"),
    },
    {
      label: "Open Settings",
      desc: "Configure Gemini, Ollama & theme",
      icon: Settings,
      onClick: () => navigate("/settings"),
    },
  ];

  const geminiOk = data?.providers?.gemini?.available;
  const ollamaOk = data?.providers?.ollama?.available;
  const maxClauses = Math.max(
    1,
    ...DOMAIN_META.map((d) => data?.categories?.[d.key]?.clauses || 0)
  );

  return (
    <WorkspaceShell>
      {/* Hero Greeting Card */}
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4 }}
        className="rounded-3xl bg-gradient-to-br from-[#070B18] via-[#090D1B] to-[#17163E] text-white p-6 sm:p-8 border border-[#00F0FF]/25 shadow-[0_18px_50px_rgba(7,11,24,0.45),0_0_28px_rgba(36,107,253,0.2)] relative overflow-hidden"
      >
        <div className="absolute -right-12 -top-12 w-56 h-56 rounded-full bg-[#00F0FF]/15 blur-3xl pointer-events-none" />
        <div className="absolute -left-12 -bottom-12 w-48 h-48 rounded-full bg-[#8157FF]/20 blur-3xl pointer-events-none" />
        <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1 rounded-full bg-[#246BFD]/20 text-[#00F0FF] border border-[#00F0FF]/30">
              <Sparkles className="w-3.5 h-3.5" />
              Authenticated Workspace
            </span>
            <h1 className="mt-3 font-display text-2xl sm:text-3xl font-extrabold">
              Welcome back, {user?.full_name}
            </h1>
            <p className="mt-1 text-sm text-[#94A8C7]">
              Your personal AI-powered rights awareness workspace.
            </p>
          </div>
          <Link
            to="/chat?new=1"
            className="btn-glossy px-5 py-3 rounded-2xl text-sm font-semibold text-white inline-flex items-center gap-2 self-start md:self-auto"
          >
            <MessageSquarePlus className="w-4 h-4" />
            <span>New AI Chat</span>
          </Link>
        </div>
      </motion.div>

      {error && (
        <div className="mt-4 p-4 rounded-2xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-500/30 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      {/* Real Application Metrics */}
      <div className="mt-6 grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          {
            label: "TOTAL CONVERSATIONS",
            val: loading ? "…" : data?.total_conversations ?? 0,
            sub: "Private isolated threads",
            icon: MessageSquareText,
            color: "text-[#246BFD]",
          },
          {
            label: "INDEXED DOCUMENTS",
            val: loading ? "…" : data?.total_documents ?? 0,
            sub: loading ? "…" : `${data?.total_clauses ?? 0} extracted clause chunks`,
            icon: FileText,
            color: "text-[#00F0FF]",
          },
          {
            label: "ACTIVE AI ENGINE",
            val: loading ? "…" : data?.active_provider_mode || "automatic",
            sub: "Unified Gemini / Ollama pipeline",
            icon: Cpu,
            color: "text-[#8157FF]",
            capitalize: true,
          },
        ].map((card, i) => {
          const Icon = card.icon;
          return (
            <motion.div
              key={card.label}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.35, delay: i * 0.05 }}
              className="card-surface p-5"
            >
              <div className="flex items-center justify-between text-xs font-semibold text-slate-500 dark:text-[#94A8C7]">
                <span>{card.label}</span>
                <Icon className={`w-4 h-4 ${card.color}`} />
              </div>
              <div className={`mt-2 font-display text-3xl font-extrabold ${card.capitalize ? "capitalize text-2xl" : ""}`}>
                {card.val}
              </div>
              <div className="mt-1 text-xs text-slate-500 dark:text-[#94A8C7]">{card.sub}</div>
            </motion.div>
          );
        })}

        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35, delay: 0.15 }}
          className="card-surface p-5"
        >
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500 dark:text-[#94A8C7]">
            <span>PROVIDER HEALTH</span>
            <span
              className={`w-2.5 h-2.5 rounded-full ${
                geminiOk || ollamaOk ? "bg-emerald-500 shadow-[0_0_8px_#10b981]" : "bg-amber-500"
              }`}
            />
          </div>
          <div className="mt-2.5 space-y-1.5 text-xs font-medium">
            <div className="flex items-center justify-between">
              <span>Gemini API</span>
              <span className={geminiOk ? "text-emerald-600 dark:text-emerald-400" : "text-amber-600"}>
                {loading ? "…" : geminiOk ? "Healthy" : "Unconfigured"}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span>Ollama Local</span>
              <span className={ollamaOk ? "text-emerald-600 dark:text-[#00F0FF]" : "text-slate-400"}>
                {loading ? "…" : ollamaOk ? "Connected" : "Offline"}
              </span>
            </div>
          </div>
        </motion.div>
      </div>

      {/* Quick Actions */}
      <div className="mt-8">
        <h2 className="font-display text-lg font-bold mb-3">Quick Actions</h2>
        <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-3">
          {quickActions.map((act) => {
            const Icon = act.icon;
            return (
              <button
                key={act.label}
                type="button"
                onClick={act.onClick}
                className={`text-left p-4 rounded-2xl ${
                  act.primary ? "btn-glossy text-white" : "btn-glossy-surface"
                }`}
              >
                <Icon className={`w-5 h-5 ${act.primary ? "text-[#00F0FF]" : "text-[#246BFD]"}`} />
                <div className="mt-3 font-semibold text-sm">{act.label}</div>
                <div className={`text-xs mt-0.5 ${act.primary ? "text-white/85" : "text-slate-500 dark:text-[#94A8C7]"}`}>
                  {act.desc}
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Three-Part Real Data Grid: Legal Domains + Visual Corpus Stats + Recent Activity & Docs */}
      <div className="mt-8 grid lg:grid-cols-3 gap-6">
        {/* Legal Domains + Real Clause Distribution Bar Visualization */}
        <div className="card-surface p-6 space-y-5">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-lg font-bold flex items-center gap-2">
              <BarChart3 className="w-4 h-4 text-[#00F0FF]" /> Legal Domains
            </h2>
            <Link to="/library" className="text-xs font-semibold text-[#246BFD] hover:underline">
              Manage →
            </Link>
          </div>
          <div className="space-y-3">
            {DOMAIN_META.map((dom) => {
              const Icon = dom.icon;
              const stats = data?.categories?.[dom.key] || { documents: 0, verified_documents: 0, clauses: 0 };
              const pct = stats.clauses > 0 ? Math.max(8, Math.round((stats.clauses / maxClauses) * 100)) : 0;
              return (
                <Link
                  key={dom.key}
                  to={dom.to}
                  className="block p-3.5 rounded-xl bg-slate-50 dark:bg-white/5 hover:bg-[#EEF3FF] dark:hover:bg-[#246BFD]/15 border border-transparent hover:border-[#00F0FF]/30 transition-all"
                >
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2.5">
                      <div className="w-8 h-8 rounded-lg bg-[#246BFD]/12 text-[#246BFD] dark:text-[#00F0FF] flex items-center justify-center">
                        <Icon className="w-4 h-4" />
                      </div>
                      <div>
                        <div className="text-sm font-semibold">{dom.label}</div>
                        <div className="text-[11px] text-slate-500 dark:text-[#94A8C7]">
                          {stats.documents === 0
                            ? "Empty corpus"
                            : `${stats.documents} PDF · ${stats.clauses} clauses · ${stats.verified_documents} verified`}
                        </div>
                      </div>
                    </div>
                    <ArrowRight className="w-4 h-4 text-slate-400" />
                  </div>
                  <div className="mt-2.5 h-1.5 w-full rounded-full bg-slate-200 dark:bg-white/10 overflow-hidden">
                    <div
                      style={{ width: `${pct}%` }}
                      className="h-full rounded-full bg-gradient-to-r from-[#246BFD] via-[#00F0FF] to-[#8157FF] transition-all duration-500"
                    />
                  </div>
                </Link>
              );
            })}
          </div>
        </div>

        {/* Recent Conversations */}
        <div className="card-surface p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-display text-lg font-bold">Recent Conversations</h2>
            <Link to="/chat" className="text-xs font-semibold text-[#246BFD] hover:underline">
              Open Chatbot →
            </Link>
          </div>
          {loading ? (
            <div className="text-sm text-slate-500">Loading conversations...</div>
          ) : !data?.recent_conversations?.length ? (
            <div className="p-6 rounded-2xl bg-slate-50 dark:bg-white/5 text-center">
              <p className="text-sm text-slate-600 dark:text-[#94A8C7]">
                No conversations yet. Start a chat to ask a rights or general question.
              </p>
              <Link
                to="/chat?new=1"
                className="mt-3 inline-flex items-center gap-1.5 text-xs font-semibold text-[#246BFD] hover:underline"
              >
                Start First Conversation <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          ) : (
            <div className="space-y-2.5">
              {data.recent_conversations.map((conv) => (
                <button
                  key={conv.id}
                  type="button"
                  onClick={() => navigate(`/chat?id=${conv.id}`)}
                  className="w-full text-left p-3.5 rounded-xl bg-slate-50 dark:bg-white/5 hover:bg-[#EEF3FF] dark:hover:bg-[#246BFD]/15 transition-colors flex items-center justify-between gap-3"
                >
                  <div className="min-w-0">
                    <div className="text-sm font-semibold truncate">{conv.title}</div>
                    <div className="text-xs text-slate-500 dark:text-[#94A8C7] truncate mt-0.5">
                      {conv.last_preview}
                    </div>
                  </div>
                  <span className="shrink-0 text-[11px] font-medium px-2.5 py-1 rounded-full bg-white dark:bg-white/10 border border-slate-200 dark:border-white/10">
                    {conv.message_count} msgs
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Recently Uploaded Documents */}
        <div className="card-surface p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-display text-lg font-bold">Recent Documents</h2>
            <Link to="/library" className="text-xs font-semibold text-[#246BFD] hover:underline">
              Upload PDF →
            </Link>
          </div>
          {loading ? (
            <div className="text-sm text-slate-500">Loading documents...</div>
          ) : !data?.recent_documents?.length ? (
            <div className="p-6 rounded-2xl bg-slate-50 dark:bg-white/5 text-center">
              <p className="text-sm text-slate-600 dark:text-[#94A8C7]">
                No documents uploaded yet. Upload verified legal or policy PDFs to enable exact clause citations.
              </p>
              <Link
                to="/library"
                className="mt-3 inline-flex items-center gap-1.5 text-xs font-semibold text-[#246BFD] hover:underline"
              >
                Open Document Library <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          ) : (
            <div className="space-y-2.5">
              {data.recent_documents.map((doc) => (
                <Link
                  key={doc.doc_id}
                  to="/library"
                  className="block p-3.5 rounded-xl bg-slate-50 dark:bg-white/5 hover:bg-[#EEF3FF] dark:hover:bg-[#246BFD]/15 transition-colors"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold truncate">{doc.filename}</span>
                    <span
                      className={`shrink-0 text-[10px] font-semibold px-2 py-0.5 rounded-full ${
                        doc.source_status === "verified_official"
                          ? "bg-emerald-500/15 text-emerald-600 dark:text-emerald-300"
                          : "bg-amber-500/15 text-amber-600 dark:text-amber-300"
                      }`}
                    >
                      {doc.source_status === "verified_official" ? "Verified" : "Unverified"}
                    </span>
                  </div>
                  <div className="text-xs text-slate-500 dark:text-[#94A8C7] mt-1">
                    {doc.category.replace("_", " ")} · {doc.page_count}p · {doc.clause_count} clauses
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>
    </WorkspaceShell>
  );
}
