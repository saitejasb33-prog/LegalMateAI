import React from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  ArrowRight,
  BookOpen,
  Briefcase,
  Cpu,
  FileCheck2,
  Globe2,
  GraduationCap,
  Home,
  MessageSquareText,
  Scale,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
} from "lucide-react";
import { BrandLogo, HeroBackdrop, LawJusticeAIVisual } from "../components/AmbientVisuals";
import { FloatingNav } from "../components/FloatingNav";
import { Navbar } from "../components/Navbar";
import { useAuth } from "../context/AuthContext";

const FEATURES = [
  {
    icon: MessageSquareText,
    title: "AI Legal Assistant",
    desc: "Natural conversational intelligence routing legal questions to RAG while answering practical and educational queries smoothly.",
  },
  {
    icon: ShoppingBag,
    title: "Consumer Rights Awareness",
    desc: "Understand refunds, defective goods, warranties, unfair trade practices, and grievance escalation steps.",
  },
  {
    icon: Home,
    title: "Tenant Rights Guidance",
    desc: "Explore documented tenancy provisions, security deposit returns, and notice obligations.",
  },
  {
    icon: GraduationCap,
    title: "Student Grievance Assistance",
    desc: "Navigate institutional grievance rules, fee refund policies, and original certificate protection.",
  },
  {
    icon: Briefcase,
    title: "Workplace Leave Information",
    desc: "Clarify documented casual, medical, earned, and parental leave rules from uploaded HR policies.",
  },
  {
    icon: Globe2,
    title: "Multilingual AI Support",
    desc: "Understands English, Hindi, Kannada, Telugu, Punjabi, and Hinglish, responding in your language.",
  },
  {
    icon: FileCheck2,
    title: "Verified Document Citations",
    desc: "Every document-grounded legal response cites exact filename, section/clause, and page verified against retrieved chunks.",
  },
  {
    icon: Cpu,
    title: "Gemini / Ollama AI Engines",
    desc: "Run cloud Gemini models or private local Ollama models with automatic fallback through one shared pipeline.",
  },
];

const WORKFLOW_STEPS = [
  {
    step: "01",
    title: "Ask Any Question",
    desc: "Type naturally in English, Hinglish, Hindi, Kannada, Telugu, or Punjabi—or attach a PDF directly in chat.",
  },
  {
    step: "02",
    title: "Intent Routing & Clause Retrieval",
    desc: "LegalMateAI classifies intent and retrieves exact clause-level evidence from ChromaDB for supported legal domains.",
  },
  {
    step: "03",
    title: "Plain-Language Guidance + Citations",
    desc: "Receive structured rights, applicable rules, practical steps, authority guidance, and inspectable source citations.",
  },
];

const DOMAINS = [
  {
    icon: ShoppingBag,
    title: "Consumer Rights",
    desc: "Refunds, defective goods, deceptive ads, and consumer commissions.",
    to: "/consumer-rights",
    accent: "from-[#246BFD] to-[#00F0FF]",
  },
  {
    icon: Home,
    title: "Tenant Rights",
    desc: "Security deposits, lease terms, rent increases, and eviction rules.",
    to: "/tenant-rights",
    accent: "from-[#246BFD] to-[#8157FF]",
  },
  {
    icon: GraduationCap,
    title: "Student Grievances",
    desc: "Academic grievances, fee refunds, and document retention rules.",
    to: "/student-grievances",
    accent: "from-[#8157FF] to-[#00F0FF]",
  },
  {
    icon: Briefcase,
    title: "Workplace Leave",
    desc: "Sick, earned, casual, and statutory leave provisions in policies.",
    to: "/workplace-leave",
    accent: "from-[#246BFD] to-[#8157FF]",
  },
];

export function HomePage() {
  const { user, meta } = useAuth();

  return (
    <div className="min-h-screen flex flex-col bg-white text-[#080817]">
      <Navbar darkHero />

      {/* Section 1: Cinematic Midnight Hero */}
      <HeroBackdrop className="pt-12 pb-24 sm:pt-20 sm:pb-28">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 grid lg:grid-cols-2 gap-12 items-center">
          <motion.div
            initial={{ opacity: 0, y: 22 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6 }}
          >
            <span className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full text-xs font-semibold bg-[#3867FF]/15 text-[#C4B5FD] border border-[#8B5CF6]/30">
              <Sparkles className="w-3.5 h-3.5 text-[#A855F7]" />
              CSE276 AI Foundations · Grounded Legal Awareness
            </span>

            <h1 className="mt-6 font-display text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight leading-[1.08] text-white">
              Know Your Rights.{" "}
              <span className="gradient-text-light">Own Your Future.</span>
            </h1>

            <p className="mt-6 text-base sm:text-lg text-[#CBD5E1] max-w-xl leading-relaxed">
              Your intelligent companion for understanding legal rights, consumer protection and everyday
              questions.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-4">
              <Link
                to={user ? "/dashboard" : "/signup"}
                className="btn-primary-glow px-6 py-3.5 rounded-2xl text-sm sm:text-base font-semibold text-white inline-flex items-center gap-2"
              >
                <span>{user ? "Go to Workspace" : "Get Started"}</span>
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                to="/consumer-rights"
                className="px-6 py-3.5 rounded-2xl text-sm sm:text-base font-semibold text-white glass-dark border border-white/20 hover:bg-white/10 transition-colors inline-flex items-center gap-2"
              >
                <BookOpen className="w-4 h-4 text-[#A855F7]" />
                <span>Explore Consumer Rights</span>
              </Link>
            </div>

            <div className="mt-8 flex flex-wrap items-center gap-6 text-xs text-[#A1A1B5]">
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck className="w-4 h-4 text-emerald-400" />
                Metadata-Verified Citations
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Cpu className="w-4 h-4 text-[#3867FF]" />
                Gemini &amp; Local Ollama
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Scale className="w-4 h-4 text-[#8B5CF6]" />
                No Fabricated Provisions
              </span>
            </div>
          </motion.div>

          <div className="relative">
            <LawJusticeAIVisual />
          </div>
        </div>
      </HeroBackdrop>

      {/* Section 2: Clean Light Surface — 8 Core Capabilities */}
      <section id="features" className="py-20 bg-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center max-w-2xl mx-auto">
            <span className="text-xs font-bold uppercase tracking-widest text-[#3867FF]">
              Platform Capabilities
            </span>
            <h2 className="mt-2 font-display text-3xl sm:text-4xl font-extrabold text-[#080817]">
              Built for Clarity, Evidence, and Everyday Utility
            </h2>
            <p className="mt-3 text-slate-600 text-sm sm:text-base">
              Translating complex consumer, tenancy, student, and leave provisions into plain language
              backed by inspectable source citations.
            </p>
          </div>

          <div className="mt-12 grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {FEATURES.map((feat, idx) => {
              const Icon = feat.icon;
              return (
                <motion.div
                  key={feat.title}
                  initial={{ opacity: 0, y: 16 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true, amount: 0.2 }}
                  transition={{ duration: 0.35, delay: idx * 0.04 }}
                  className="group p-6 rounded-2xl bg-[#F7F6FC] hover:bg-white border border-slate-200/80 hover:border-[#3867FF]/35 hover:shadow-card transition-all"
                >
                  <div className="w-11 h-11 rounded-xl bg-gradient-to-br from-[#3867FF]/15 to-[#8B5CF6]/15 text-[#2563EB] flex items-center justify-center group-hover:scale-105 transition-transform">
                    <Icon className="w-5 h-5" />
                  </div>
                  <h3 className="mt-4 font-display font-bold text-base text-[#080817]">{feat.title}</h3>
                  <p className="mt-2 text-xs sm:text-sm text-slate-600 leading-relaxed">{feat.desc}</p>
                </motion.div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Section 3: Soft Lavender Surface — 3-Step Workflow */}
      <section id="workflow" className="py-20 bg-[#F2EEFF]">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center max-w-2xl mx-auto">
            <span className="text-xs font-bold uppercase tracking-widest text-[#8B5CF6]">
              How It Works
            </span>
            <h2 className="mt-2 font-display text-3xl sm:text-4xl font-extrabold text-[#080817]">
              From Question to Verified Guidance in Three Steps
            </h2>
          </div>

          <div className="mt-12 grid md:grid-cols-3 gap-6">
            {WORKFLOW_STEPS.map((s) => (
              <div
                key={s.step}
                className="p-7 rounded-2xl bg-white border border-[#8B5CF6]/15 shadow-card relative overflow-hidden"
              >
                <span className="font-display text-4xl font-extrabold gradient-text opacity-85">
                  {s.step}
                </span>
                <h3 className="mt-3 font-display text-xl font-bold text-[#080817]">{s.title}</h3>
                <p className="mt-2 text-sm text-slate-600 leading-relaxed">{s.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Section 4: White Surface — Legal Domains */}
      <section className="py-20 bg-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-10">
            <div>
              <span className="text-xs font-bold uppercase tracking-widest text-[#3867FF]">
                Supported Legal Domains
              </span>
              <h2 className="mt-2 font-display text-3xl font-extrabold text-[#080817]">
                Focused Rights Coverage
              </h2>
            </div>
            <Link
              to="/consumer-rights"
              className="text-sm font-semibold text-[#2563EB] hover:underline inline-flex items-center gap-1"
            >
              Read Consumer Rights Guide <ArrowRight className="w-4 h-4" />
            </Link>
          </div>

          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {DOMAINS.map((dom) => {
              const Icon = dom.icon;
              return (
                <Link
                  key={dom.title}
                  to={dom.to}
                  className="group p-6 rounded-2xl border border-slate-200 bg-white hover:border-[#8B5CF6]/45 hover:shadow-card transition-all flex flex-col justify-between"
                >
                  <div>
                    <div
                      className={`w-11 h-11 rounded-xl bg-gradient-to-br ${dom.accent} text-white flex items-center justify-center shadow-glow`}
                    >
                      <Icon className="w-5 h-5" />
                    </div>
                    <h3 className="mt-4 font-display font-bold text-lg text-[#080817]">{dom.title}</h3>
                    <p className="mt-2 text-sm text-slate-600">{dom.desc}</p>
                  </div>
                  <div className="mt-5 text-xs font-semibold text-[#3867FF] inline-flex items-center gap-1 group-hover:translate-x-1 transition-transform">
                    Explore Domain <ArrowRight className="w-3.5 h-3.5" />
                  </div>
                </Link>
              );
            })}
          </div>
        </div>
      </section>

      {/* Section 5: Final Midnight CTA */}
      <HeroBackdrop className="py-20">
        <div className="max-w-4xl mx-auto px-4 text-center">
          <h2 className="font-display text-3xl sm:text-4xl font-extrabold text-white">
            Understanding Your Rights Starts Here.
          </h2>
          <p className="mt-4 text-base text-[#CBD5E1] max-w-2xl mx-auto">
            Sign in to chat with Gemini or local Ollama, upload verified legal PDFs, and inspect exact
            clause-level citations.
          </p>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-4">
            <Link
              to={user ? "/chat" : "/signup"}
              className="btn-primary-glow px-7 py-3.5 rounded-2xl text-sm sm:text-base font-semibold text-white inline-flex items-center gap-2"
            >
              <span>Start Using LegalMateAI</span>
              <ArrowRight className="w-4 h-4" />
            </Link>
          </div>
        </div>
      </HeroBackdrop>

      {/* Footer */}
      <footer className="bg-[#070B18] text-[#94A8C7] border-t border-white/10 py-8 px-4">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4 text-xs">
          <BrandLogo size={30} />
          <p className="text-center sm:text-right max-w-xl">{meta.disclaimer}</p>
        </div>
      </footer>
      <FloatingNav />
    </div>
  );
}
