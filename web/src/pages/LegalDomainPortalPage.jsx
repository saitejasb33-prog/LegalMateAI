import React, { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import {
  AlertTriangle,
  ArrowRight,
  BookOpen,
  Briefcase,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  FileCheck2,
  FolderOpen,
  GraduationCap,
  Home,
  Info,
  Layers,
  MessageSquare,
  MessageSquarePlus,
  Scale,
  Search,
  Shield,
  ShoppingBag,
} from "lucide-react";
import { HeroBackdrop } from "../components/AmbientVisuals";
import { FloatingNav } from "../components/FloatingNav";
import { Navbar } from "../components/Navbar";
import { WorkspaceShell } from "../components/WorkspaceShell";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../lib/api";

const ICON_MAP = {
  shield: Shield,
  info: Info,
  layers: Layers,
  "message-square": MessageSquare,
  scale: Scale,
  "book-open": BookOpen,
};

const DOMAIN_BADGES = {
  consumer_protection: { label: "Consumer Rights Awareness Portal", icon: ShoppingBag },
  tenant_rental: { label: "Tenant & Rental Rights Portal", icon: Home },
  student_grievance: { label: "Student Grievance Redressal Portal", icon: GraduationCap },
  workplace_leave: { label: "Workplace Leave Rights Portal", icon: Briefcase },
};

function DomainPortalBody({ category }) {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [portal, setPortal] = useState(null);
  const [expandedId, setExpandedId] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [loading, setLoading] = useState(true);

  const badge = DOMAIN_BADGES[category] || DOMAIN_BADGES.consumer_protection;
  const BadgeIcon = badge.icon;

  useEffect(() => {
    let active = true;
    setLoading(true);
    apiFetch(`/api/domains/${encodeURIComponent(category)}/portal`)
      .then((res) => {
        if (active) {
          setPortal(res);
          if (res?.topics?.length) {
            setExpandedId(res.topics[0].id);
          }
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [category, user]);

  const askAboutTopic = (topicTitle) => {
    const prompt = `Explain ${topicTitle} under ${badge.label} and what practical steps and authorities apply.`;
    const target = `/chat?domain=${encodeURIComponent(category)}&q=${encodeURIComponent(prompt)}`;
    if (user) {
      navigate(target);
    } else {
      navigate("/login", { state: { from: target } });
    }
  };

  const filteredTopics = useMemo(() => {
    const topics = portal?.topics || [];
    const q = searchQuery.trim().toLowerCase();
    if (!q) return topics;
    return topics.filter(
      (t) =>
        t.title.toLowerCase().includes(q) ||
        t.summary.toLowerCase().includes(q) ||
        t.explanation.toLowerCase().includes(q) ||
        (t.verified_provisions || []).some((p) => p.excerpt.toLowerCase().includes(q))
    );
  }, [portal, searchQuery]);

  const filteredGuides = useMemo(() => {
    const guides = portal?.guides || [];
    const q = searchQuery.trim().toLowerCase();
    if (!q) return guides;
    return guides.filter(
      (g) => g.title.toLowerCase().includes(q) || g.summary.toLowerCase().includes(q)
    );
  }, [portal, searchQuery]);

  return (
    <div className="space-y-8">
      {/* Cinematic Midnight Header */}
      <HeroBackdrop className="rounded-3xl p-7 sm:p-10 border border-[#00F0FF]/25 shadow-glow">
        <div className="max-w-3xl">
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-[#246BFD]/20 text-[#00F0FF] border border-[#00F0FF]/35">
            <BadgeIcon className="w-3.5 h-3.5" />
            {badge.label}
          </span>
          <h1 className="mt-4 font-display text-3xl sm:text-4xl font-extrabold text-white">
            {portal?.heading || badge.label}
          </h1>
          <p className="mt-2.5 text-sm sm:text-base text-[#CBD5E1]">{portal?.subtitle}</p>
          <div className="mt-6 flex flex-wrap gap-3">
            <button
              type="button"
              onClick={() => askAboutTopic(portal?.heading || badge.label)}
              className="btn-glossy px-5 py-2.5 rounded-xl text-sm font-semibold text-white inline-flex items-center gap-2"
            >
              <MessageSquarePlus className="w-4 h-4" />
              <span>Ask LegalMateAI about this Domain</span>
            </button>
            {user && (
              <Link
                to="/library"
                className="btn-glossy-glass px-5 py-2.5 rounded-xl text-sm font-semibold text-white inline-flex items-center gap-2"
              >
                <FolderOpen className="w-4 h-4 text-[#00F0FF]" />
                <span>Upload Source PDFs</span>
              </Link>
            )}
          </div>
        </div>
      </HeroBackdrop>

      {/* Honest Corpus Verification Status + Live Search Bar */}
      <div className="grid lg:grid-cols-3 gap-4 items-stretch">
        <div
          className={`lg:col-span-2 p-4 rounded-2xl border text-xs sm:text-sm flex items-start gap-3 ${
            portal?.corpus_status?.corpus_available
              ? "bg-emerald-50 dark:bg-emerald-950/30 border-emerald-200 dark:border-emerald-500/30 text-emerald-900 dark:text-emerald-200"
              : "bg-[#EEF3FF] dark:bg-[#090D1B] border-[#246BFD]/25 text-slate-700 dark:text-[#CBD5E1]"
          }`}
        >
          {portal?.corpus_status?.corpus_available ? (
            <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />
          ) : (
            <AlertTriangle className="w-5 h-5 text-[#246BFD] dark:text-[#00F0FF] shrink-0 mt-0.5" />
          )}
          <div>
            <div className="font-semibold">
              {portal?.corpus_status?.corpus_available
                ? "Document Corpus Active for Verification"
                : "Educational Awareness Mode (No Verified Source PDFs Attached)"}
            </div>
            <p className="mt-0.5 opacity-90">{portal?.corpus_status?.note}</p>
          </div>
        </div>

        <div className="card-surface p-3 flex items-center gap-2">
          <Search className="w-4 h-4 text-slate-400 shrink-0 ml-1" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search topics, procedures, or clauses..."
            className="w-full bg-transparent text-sm focus:outline-none"
          />
        </div>
      </div>

      {/* Expandable Topic Cards */}
      <div>
        <h2 className="font-display text-2xl font-extrabold mb-4">Core Topics &amp; Provisions</h2>
        {loading ? (
          <div className="card-surface p-6 text-sm text-slate-500">Loading domain knowledge...</div>
        ) : !filteredTopics.length ? (
          <div className="card-surface p-6 text-sm text-slate-500">
            No topics matched &ldquo;{searchQuery}&rdquo;.
          </div>
        ) : (
          <div className="grid md:grid-cols-2 gap-4">
            {filteredTopics.map((topic) => {
              const Icon = ICON_MAP[topic.icon] || Shield;
              const isOpen = expandedId === topic.id;
              return (
                <motion.div layout key={topic.id} className="card-surface overflow-hidden">
                  <button
                    type="button"
                    onClick={() => setExpandedId(isOpen ? "" : topic.id)}
                    className="w-full p-5 text-left flex items-start justify-between gap-3 hover:bg-slate-50 dark:hover:bg-white/5 transition-colors"
                  >
                    <div className="flex items-start gap-3.5">
                      <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#246BFD]/15 to-[#00F0FF]/15 text-[#246BFD] dark:text-[#00F0FF] flex items-center justify-center shrink-0">
                        <Icon className="w-5 h-5" />
                      </div>
                      <div>
                        <div className="font-display font-bold text-base">{topic.title}</div>
                        <div className="text-xs text-slate-600 dark:text-[#94A8C7] mt-1">{topic.summary}</div>
                      </div>
                    </div>
                    {isOpen ? (
                      <ChevronUp className="w-4 h-4 text-slate-400 shrink-0 mt-1" />
                    ) : (
                      <ChevronDown className="w-4 h-4 text-slate-400 shrink-0 mt-1" />
                    )}
                  </button>

                  {isOpen && (
                    <div className="px-5 pb-5 pt-2 border-t border-slate-100 dark:border-white/10 space-y-4 text-sm">
                      <div>
                        <span className="inline-block text-[11px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-[#EEF3FF] dark:bg-[#246BFD]/20 text-[#246BFD] dark:text-[#00F0FF]">
                          General Educational Explanation
                        </span>
                        <p className="mt-2 text-slate-700 dark:text-slate-300 leading-relaxed">
                          {topic.explanation}
                        </p>
                      </div>

                      <div>
                        <div className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-[#94A8C7]">
                          Practical Examples
                        </div>
                        <ul className="mt-1.5 list-disc list-inside space-y-1 text-xs sm:text-sm text-slate-600 dark:text-slate-300">
                          {topic.examples.map((ex, i) => (
                            <li key={i}>{ex}</li>
                          ))}
                        </ul>
                      </div>

                      <div className="p-3 rounded-xl bg-slate-50 dark:bg-white/5 text-xs">
                        <strong>Why it matters:</strong> {topic.why_it_matters}
                      </div>

                      {topic.has_document_provisions ? (
                        <div className="space-y-2">
                          <div className="text-xs font-bold uppercase tracking-wider text-emerald-600 dark:text-emerald-400 flex items-center gap-1.5">
                            <FileCheck2 className="w-3.5 h-3.5" />
                            Retrieved Corpus Clauses
                          </div>
                          {topic.verified_provisions.map((prov, idx) => (
                            <div
                              key={idx}
                              className="p-3 rounded-xl border border-emerald-200 dark:border-emerald-500/30 bg-emerald-50/70 dark:bg-emerald-950/20 text-xs"
                            >
                              <div className="font-semibold">
                                {prov.filename} · {prov.section_clause} · Page {prov.page_range || prov.page_number}
                                <span className="ml-2 px-2 py-0.5 rounded-full bg-white dark:bg-black/30 text-[10px]">
                                  {prov.is_verified_official ? "Verified Official" : "User-Uploaded (Unverified)"}
                                </span>
                              </div>
                              <p className="mt-1.5 text-slate-700 dark:text-slate-300">{prov.excerpt}</p>
                            </div>
                          ))}
                        </div>
                      ) : (
                        <div className="p-3 rounded-xl border border-dashed border-slate-300 dark:border-white/15 text-xs text-slate-500 dark:text-[#94A8C7]">
                          <strong>Source Verification Status:</strong> No matching clause from an uploaded PDF is
                          linked yet. Upload a verified document in the Document Library to attach exact citations.
                        </div>
                      )}

                      <button
                        type="button"
                        onClick={() => askAboutTopic(topic.title)}
                        className="btn-glossy-surface px-3.5 py-2 rounded-xl text-xs font-semibold text-[#246BFD] dark:text-[#00F0FF] inline-flex items-center gap-1.5"
                      >
                        Ask LegalMateAI about {topic.title} <ArrowRight className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  )}
                </motion.div>
              );
            })}
          </div>
        )}
      </div>

      {/* Procedures & Relevant Authorities Guides */}
      <div>
        <h2 className="font-display text-2xl font-extrabold mb-4">Procedures &amp; Relevant Authorities</h2>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {filteredGuides.map((g) => (
            <div key={g.id} className="card-surface p-5 flex flex-col justify-between">
              <div>
                <span className="text-[10px] font-bold uppercase tracking-wider text-[#8157FF] dark:text-[#00F0FF]">
                  Educational Guide
                </span>
                <h3 className="mt-1 font-display font-bold text-base">{g.title}</h3>
                <p className="mt-2 text-xs sm:text-sm text-slate-600 dark:text-[#94A8C7] leading-relaxed">
                  {g.summary}
                </p>
              </div>
              <button
                type="button"
                onClick={() => askAboutTopic(g.title)}
                className="mt-4 text-xs font-semibold text-[#246BFD] dark:text-[#00F0FF] hover:underline inline-flex items-center gap-1 self-start"
              >
                Ask AI Assistant <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export function LegalDomainPortalPage({ category, allowPublic = false }) {
  const { user } = useAuth();
  if (user) {
    return (
      <WorkspaceShell>
        <DomainPortalBody category={category} />
      </WorkspaceShell>
    );
  }
  if (allowPublic) {
    return (
      <div className="min-h-screen flex flex-col bg-[#F4F7FF] dark:bg-[#070B18]">
        <Navbar darkHero={false} />
        <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 pb-20">
          <DomainPortalBody category={category} />
        </main>
        <FloatingNav />
      </div>
    );
  }
  return (
    <WorkspaceShell>
      <DomainPortalBody category={category} />
    </WorkspaceShell>
  );
}
