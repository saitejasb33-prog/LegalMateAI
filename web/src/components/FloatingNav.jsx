import React, { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import {
  Briefcase,
  FolderOpen,
  GraduationCap,
  Home,
  LayoutGrid,
  LogOut,
  Menu,
  MessageSquareText,
  Settings,
  ShoppingBag,
  User,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

const NAV_ITEMS = [
  { label: "Dashboard", to: "/dashboard", icon: LayoutGrid },
  { label: "AI Chatbot", to: "/chat", icon: MessageSquareText },
  { label: "Consumer Rights", to: "/consumer-rights", icon: ShoppingBag },
  { label: "Tenant Rights", to: "/tenant-rights", icon: Home },
  { label: "Student Grievances", to: "/student-grievances", icon: GraduationCap },
  { label: "Workplace Leave", to: "/workplace-leave", icon: Briefcase },
  { label: "Document Library", to: "/library", icon: FolderOpen },
  { label: "Profile", to: "/profile", icon: User },
  { label: "Settings", to: "/settings", icon: Settings },
];

export function FloatingNav() {
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const [isOpen, setIsOpen] = useState(false);
  const [isHovered, setIsHovered] = useState(false);
  const [hoveredLabel, setHoveredLabel] = useState("");
  const containerRef = useRef(null);

  // Close on Escape key and click outside
  useEffect(() => {
    if (!isOpen) return;

    const onKeyDown = (e) => {
      if (e.key === "Escape") {
        setIsOpen(false);
      }
    };

    const onPointerDown = (e) => {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setIsOpen(false);
      }
    };

    document.addEventListener("keydown", onKeyDown);
    document.addEventListener("mousedown", onPointerDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      document.removeEventListener("mousedown", onPointerDown);
    };
  }, [isOpen]);

  // Close menu on route change
  useEffect(() => {
    setIsOpen(false);
  }, [location.pathname]);

  if (!user) return null;

  const handleNavigate = (to) => {
    setIsOpen(false);
    navigate(to);
  };

  const handleLogout = async () => {
    setIsOpen(false);
    await logout();
    navigate("/login");
  };

  const showExpandedLabel = isHovered || isOpen;

  return (
    <div
      ref={containerRef}
      className="fixed bottom-5 right-5 z-50 flex flex-col items-end gap-3 select-none"
      aria-label="Floating Navigation"
    >
      {/* Floating Vertical Navigation Panel emerging upward from bottom-right */}
      <AnimatePresence>
        {isOpen && (
          <motion.nav
            initial={{ opacity: 0, y: 18, scale: 0.92 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 18, scale: 0.92 }}
            transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
            aria-label="Application pages"
            className="flex flex-col items-center gap-1.5 p-2.5 rounded-3xl bg-[#070B18]/90 backdrop-blur-xl border border-[#00F0FF]/35 shadow-[0_18px_50px_rgba(7,11,24,0.75),0_0_28px_rgba(36,107,253,0.3)] max-h-[72vh] overflow-y-auto sm:overflow-visible"
          >
            {NAV_ITEMS.map((item, idx) => {
              const Icon = item.icon;
              const isActive = location.pathname === item.to;
              // Stagger from bottom-most icon upward (RIGHT-BOTTOM -> RIGHT-UPPER)
              const staggerDelay = (NAV_ITEMS.length - 1 - idx) * 0.032;

              return (
                <motion.div
                  key={item.to}
                  initial={{ opacity: 0, y: 24, scale: 0.8 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: 14, scale: 0.85 }}
                  transition={{
                    duration: 0.24,
                    delay: staggerDelay,
                    ease: [0.22, 1, 0.36, 1],
                  }}
                  className="relative flex items-center"
                >
                  {/* Hover Tooltip on Left */}
                  <AnimatePresence>
                    {hoveredLabel === item.label && (
                      <motion.div
                        initial={{ opacity: 0, x: 8, scale: 0.95 }}
                        animate={{ opacity: 1, x: 0, scale: 1 }}
                        exit={{ opacity: 0, x: 6, scale: 0.95 }}
                        transition={{ duration: 0.14 }}
                        className="hidden sm:flex items-center absolute right-14 px-3 py-1.5 rounded-xl bg-[#090D1B]/95 border border-[#00F0FF]/40 text-xs font-semibold text-white whitespace-nowrap shadow-[0_0_20px_rgba(0,240,255,0.25)] pointer-events-none"
                      >
                        {item.label}
                      </motion.div>
                    )}
                  </AnimatePresence>

                  <button
                    type="button"
                    onClick={() => handleNavigate(item.to)}
                    onMouseEnter={() => setHoveredLabel(item.label)}
                    onMouseLeave={() => setHoveredLabel("")}
                    aria-label={item.label}
                    aria-current={isActive ? "page" : undefined}
                    className={`relative w-11 h-11 rounded-2xl flex items-center justify-center transition-all duration-200 ${
                      isActive
                        ? "btn-glossy text-white shadow-[0_0_20px_rgba(0,240,255,0.55)] ring-1 ring-[#00F0FF]/70"
                        : "btn-glossy-glass text-[#CBD5E1] hover:text-[#00F0FF] hover:scale-105"
                    }`}
                  >
                    <Icon className="w-[18px] h-[18px]" strokeWidth={2.1} />
                  </button>
                </motion.div>
              );
            })}

            {/* Divider before separate bottom Logout action */}
            <div className="w-7 h-px bg-gradient-to-r from-transparent via-[#00F0FF]/40 to-transparent my-1" />

            <motion.div
              initial={{ opacity: 0, y: 18, scale: 0.8 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 10, scale: 0.85 }}
              transition={{ duration: 0.2, delay: 0.02 }}
              className="relative flex items-center"
            >
              <AnimatePresence>
                {hoveredLabel === "Logout" && (
                  <motion.div
                    initial={{ opacity: 0, x: 8 }}
                    animate={{ opacity: 1, x: 0 }}
                    exit={{ opacity: 0, x: 6 }}
                    className="hidden sm:flex items-center absolute right-14 px-3 py-1.5 rounded-xl bg-[#1F0B18]/95 border border-rose-400/50 text-xs font-semibold text-rose-200 whitespace-nowrap shadow-lg pointer-events-none"
                  >
                    Logout
                  </motion.div>
                )}
              </AnimatePresence>
              <button
                type="button"
                onClick={handleLogout}
                onMouseEnter={() => setHoveredLabel("Logout")}
                onMouseLeave={() => setHoveredLabel("")}
                aria-label="Logout"
                className="w-11 h-11 rounded-2xl flex items-center justify-center bg-rose-500/15 hover:bg-rose-500/30 border border-rose-400/40 text-rose-300 hover:text-white transition-all duration-200 hover:scale-105 shadow-[0_0_16px_rgba(244,63,94,0.2)]"
              >
                <LogOut className="w-[18px] h-[18px]" strokeWidth={2.1} />
              </button>
            </motion.div>
          </motion.nav>
        )}
      </AnimatePresence>

      {/* Bottom-Right Circular -> Pill Glossy Trigger Button */}
      <motion.button
        type="button"
        onClick={() => setIsOpen((v) => !v)}
        onMouseEnter={() => setIsHovered(true)}
        onMouseLeave={() => setIsHovered(false)}
        aria-expanded={isOpen}
        aria-label={isOpen ? "Close navigation menu" : "Open navigation menu"}
        animate={{
          width: showExpandedLabel ? 126 : 54,
        }}
        transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
        className="h-[54px] rounded-full btn-glossy-glass floating-menu-trigger flex items-center justify-center gap-2.5 px-4 text-white overflow-hidden"
      >
        <span className="shrink-0 flex items-center justify-center text-[#00F0FF]">
          {isOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
        </span>
        <AnimatePresence>
          {showExpandedLabel && (
            <motion.span
              initial={{ opacity: 0, width: 0 }}
              animate={{ opacity: 1, width: "auto" }}
              exit={{ opacity: 0, width: 0 }}
              transition={{ duration: 0.2 }}
              className="font-display text-xs font-extrabold tracking-[0.18em] text-white whitespace-nowrap"
            >
              {isOpen ? "CLOSE" : "MENU"}
            </motion.span>
          )}
        </AnimatePresence>
      </motion.button>
    </div>
  );
}
