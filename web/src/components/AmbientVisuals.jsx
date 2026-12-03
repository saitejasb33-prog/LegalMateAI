import React, { useEffect, useRef } from "react";
import { motion } from "framer-motion";
import { CheckCircle2, Cpu, FileCheck2, Scale, ShieldCheck, Sparkles } from "lucide-react";

export function BrandLogo({ size = 38, darkText = false }) {
  return (
    <div className="inline-flex items-center gap-2.5 select-none">
      <div
        style={{ width: size, height: size }}
        className="relative flex items-center justify-center rounded-xl bg-gradient-to-br from-[#246BFD] via-[#1D56DB] to-[#8157FF] shadow-[0_0_24px_rgba(0,240,255,0.35)] border border-[#00F0FF]/40"
      >
        <Scale className="w-5 h-5 text-white" strokeWidth={2.2} />
        <span className="absolute -top-1 -right-1 w-2.5 h-2.5 rounded-full bg-[#00F0FF] ring-2 ring-[#070B18]" />
      </div>
      <div className="leading-tight">
        <div
          className={`font-display font-extrabold text-lg tracking-tight ${
            darkText ? "text-[#070B18] dark:text-white" : "text-white"
          }`}
        >
          LegalMate<span className="text-[#00F0FF]">AI</span>
        </div>
        <div className="text-[11px] font-medium text-[#94A8C7]">Rights &amp; Consumer AI</div>
      </div>
    </div>
  );
}

export function AnimatedParticles({ reducedMotion = false }) {
  const canvasRef = useRef(null);

  useEffect(() => {
    if (reducedMotion) return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    let animId;
    let width = (canvas.width = canvas.offsetWidth);
    let height = (canvas.height = canvas.offsetHeight);

    const onResize = () => {
      if (!canvas) return;
      width = canvas.width = canvas.offsetWidth;
      height = canvas.height = canvas.offsetHeight;
    };
    window.addEventListener("resize", onResize);

    const dots = Array.from({ length: 34 }, () => ({
      x: Math.random() * width,
      y: Math.random() * height,
      r: Math.random() * 1.8 + 0.8,
      vx: (Math.random() - 0.5) * 0.32,
      vy: (Math.random() - 0.5) * 0.32,
      alpha: Math.random() * 0.45 + 0.2,
    }));

    const draw = () => {
      ctx.clearRect(0, 0, width, height);
      for (const d of dots) {
        d.x += d.vx;
        d.y += d.vy;
        if (d.x < 0) d.x = width;
        if (d.x > width) d.x = 0;
        if (d.y < 0) d.y = height;
        if (d.y > height) d.y = 0;

        ctx.beginPath();
        ctx.arc(d.x, d.y, d.r, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(139, 92, 246, ${d.alpha})`;
        ctx.fill();
      }
      animId = requestAnimationFrame(draw);
    };
    draw();

    return () => {
      cancelAnimationFrame(animId);
      window.removeEventListener("resize", onResize);
    };
  }, [reducedMotion]);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className="pointer-events-none absolute inset-0 w-full h-full opacity-75"
    />
  );
}

export function HeroBackdrop({ children, className = "" }) {
  return (
    <div className={`relative overflow-hidden bg-[#070B18] text-white ${className}`}>
      {/* Luminous Cyber-Blue & Violet Gradients */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-40 -left-32 w-[520px] h-[520px] rounded-full bg-[#246BFD]/28 blur-[120px] animate-pulse-aura"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-44 -right-24 w-[520px] h-[520px] rounded-full bg-[#00F0FF]/18 blur-[130px] animate-pulse-aura"
      />
      <AnimatedParticles />
      {/* Subtle animated SVG wave bottom */}
      <svg
        aria-hidden="true"
        viewBox="0 0 1440 120"
        preserveAspectRatio="none"
        className="pointer-events-none absolute bottom-0 left-0 w-full h-14 opacity-20"
      >
        <defs>
          <linearGradient id="waveGrad" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#3867FF" />
            <stop offset="50%" stopColor="#8B5CF6" />
            <stop offset="100%" stopColor="#A855F7" />
          </linearGradient>
        </defs>
        <path
          fill="url(#waveGrad)"
          d="M0,64 C320,118 620,10 960,64 C1200,102 1340,84 1440,56 L1440,120 L0,120 Z"
        />
      </svg>
      <div className="relative z-10">{children}</div>
    </div>
  );
}

export function LawJusticeAIVisual() {
  return (
    <div className="relative w-full max-w-[460px] mx-auto aspect-square flex items-center justify-center">
      {/* Rotating orbital rings */}
      <motion.div
        animate={{ rotate: 360 }}
        transition={{ duration: 36, repeat: Infinity, ease: "linear" }}
        className="absolute inset-6 rounded-full border border-dashed border-[#3867FF]/35"
      />
      <motion.div
        animate={{ rotate: -360 }}
        transition={{ duration: 48, repeat: Infinity, ease: "linear" }}
        className="absolute inset-14 rounded-full border border-[#8B5CF6]/30"
      />

      {/* Glowing core */}
      <div className="absolute w-52 h-52 rounded-full bg-gradient-to-tr from-[#3867FF]/35 via-[#8B5CF6]/30 to-[#A855F7]/30 blur-2xl animate-pulse-aura" />

      {/* Central Crystalline Emblem */}
      <motion.div
        initial={{ opacity: 0, scale: 0.9 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.7 }}
        className="relative z-10 w-44 h-44 rounded-3xl glass-dark border border-white/15 shadow-glow-violet flex flex-col items-center justify-center gap-2"
      >
        <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-[#3867FF] to-[#A855F7] flex items-center justify-center shadow-glow">
          <Scale className="w-8 h-8 text-white" strokeWidth={2} />
        </div>
        <span className="text-xs font-semibold uppercase tracking-widest text-[#C4B5FD]">
          Law · AI · Evidence
        </span>
        <span className="text-[11px] text-[#A1A1B5]">Clause-Grounded RAG</span>
      </motion.div>

      {/* Floating 3D-style Glass Cards */}
      <motion.div
        animate={{ y: [0, -8, 0] }}
        transition={{ duration: 4.5, repeat: Infinity, ease: "easeInOut" }}
        className="absolute top-6 left-2 sm:left-0 glass-dark px-3.5 py-2.5 rounded-2xl shadow-glow border border-white/15 flex items-center gap-2.5"
      >
        <div className="w-8 h-8 rounded-lg bg-[#3867FF]/25 flex items-center justify-center text-[#93C5FD]">
          <FileCheck2 className="w-4 h-4" />
        </div>
        <div>
          <div className="text-xs font-semibold text-white">Exact Clause Citations</div>
          <div className="text-[10px] text-[#A1A1B5]">Metadata &amp; page verified</div>
        </div>
      </motion.div>

      <motion.div
        animate={{ y: [0, 9, 0] }}
        transition={{ duration: 5.2, repeat: Infinity, ease: "easeInOut" }}
        className="absolute bottom-10 left-1 sm:-left-2 glass-dark px-3.5 py-2.5 rounded-2xl shadow-glow-violet border border-white/15 flex items-center gap-2.5"
      >
        <div className="w-8 h-8 rounded-lg bg-[#8B5CF6]/25 flex items-center justify-center text-[#DDD6FE]">
          <Cpu className="w-4 h-4" />
        </div>
        <div>
          <div className="text-xs font-semibold text-white">Gemini &amp; Ollama</div>
          <div className="text-[10px] text-[#A1A1B5]">Automatic provider fallback</div>
        </div>
      </motion.div>

      <motion.div
        animate={{ y: [0, -7, 0] }}
        transition={{ duration: 4.9, repeat: Infinity, ease: "easeInOut", delay: 0.4 }}
        className="absolute top-1/2 -translate-y-1/2 right-1 sm:right-0 glass-dark px-3.5 py-2.5 rounded-2xl border border-white/15 flex items-center gap-2"
      >
        <ShieldCheck className="w-4 h-4 text-emerald-400" />
        <div className="text-xs font-semibold text-white flex items-center gap-1">
          Guardrails Active <Sparkles className="w-3 h-3 text-[#A855F7]" />
        </div>
      </motion.div>

      <motion.div
        animate={{ y: [0, 6, 0] }}
        transition={{ duration: 5.6, repeat: Infinity, ease: "easeInOut", delay: 0.8 }}
        className="absolute bottom-4 right-4 glass-dark px-3 py-2 rounded-xl border border-white/15 flex items-center gap-2"
      >
        <CheckCircle2 className="w-4 h-4 text-[#3867FF]" />
        <span className="text-[11px] font-medium text-white">6+ Languages Supported</span>
      </motion.div>
    </div>
  );
}
