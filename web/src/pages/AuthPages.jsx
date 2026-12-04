import React, { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { AlertCircle, ArrowRight, CheckCircle2, Eye, EyeOff, KeyRound, Lock, Mail, User } from "lucide-react";
import { BrandLogo, HeroBackdrop } from "../components/AmbientVisuals";
import { useAuth } from "../context/AuthContext";
import { apiFetch, apiUrl } from "../lib/api";

function GoogleIcon() {
  return (
    <svg viewBox="0 0 24 24" className="w-4 h-4 shrink-0" aria-hidden="true">
      <path
        fill="#4285F4"
        d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17Z"
      />
      <path
        fill="#34A853"
        d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24Z"
      />
      <path
        fill="#FBBC05"
        d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14Z"
      />
      <path
        fill="#EA4335"
        d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96Z"
      />
    </svg>
  );
}

export function AuthPage({ mode = "login" }) {
  const { login, register, user } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [rememberMe, setRememberMe] = useState(true);
  const [acceptTerms, setAcceptTerms] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

  const [forgotMode, setForgotMode] = useState(false);
  const [resetToken, setResetToken] = useState("");
  const [resetStep, setResetStep] = useState("request"); // request | confirm
  const [devTokenNotice, setDevTokenNotice] = useState("");

  const [oauthStatus, setOauthStatus] = useState({ configured: false, missing_env_vars: [] });
  const [showOauthNotice, setShowOauthNotice] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    if (user) {
      const target = location.state?.from || "/dashboard";
      navigate(target, { replace: true });
    }
  }, [user, navigate, location.state]);

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    const oauthErr = params.get("oauth_error");
    if (oauthErr) setError(oauthErr);

    apiFetch("/api/auth/google/status")
      .then(setOauthStatus)
      .catch(() => {});
  }, [location.search]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    setSubmitting(true);

    try {
      if (forgotMode) {
        if (resetStep === "request") {
          const res = await apiFetch("/api/auth/password-reset/request", {
            method: "POST",
            body: { email },
          });
          setSuccess(res.message);
          if (res.dev_reset_token) {
            setDevTokenNotice(res.dev_reset_token);
            setResetToken(res.dev_reset_token);
          }
          setResetStep("confirm");
        } else {
          const res = await apiFetch("/api/auth/password-reset/confirm", {
            method: "POST",
            body: {
              token: resetToken,
              new_password: password,
              confirm_password: confirmPassword,
            },
          });
          setSuccess(res.message);
          setForgotMode(false);
          setResetStep("request");
          setPassword("");
          setConfirmPassword("");
        }
      } else if (mode === "login") {
        await login(email, password, rememberMe);
        navigate(location.state?.from || "/dashboard", { replace: true });
      } else {
        if (!acceptTerms) {
          throw new Error("Please accept the Terms & Conditions and Educational Legal Notice to create an account.");
        }
        await register(fullName, email, password, confirmPassword);
        navigate("/dashboard", { replace: true });
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleGoogleClick = () => {
    setError("");
    if (!oauthStatus.configured) {
      setShowOauthNotice(true);
      return;
    }
    window.location.href = apiUrl("/api/auth/google/start");
  };

  return (
    <HeroBackdrop className="min-h-screen flex flex-col justify-between">
      {/* Top Bar */}
      <div className="max-w-7xl w-full mx-auto px-4 sm:px-6 py-5 flex items-center justify-between">
        <Link to="/">
          <BrandLogo />
        </Link>
        <div className="flex items-center gap-3 text-sm">
          <Link to="/" className="text-[#CBD5E1] hover:text-white transition-colors">
            Home
          </Link>
          <Link to="/consumer-rights" className="text-[#CBD5E1] hover:text-white transition-colors">
            Consumer Rights
          </Link>
        </div>
      </div>

      {/* Main Split Card */}
      <div className="flex-1 flex items-center justify-center px-4 py-8">
        <motion.div
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45 }}
          className="w-full max-w-4xl grid md:grid-cols-5 rounded-3xl overflow-hidden glass-dark border border-white/15 shadow-2xl"
        >
          {/* Left Midnight Brand Panel */}
          <div className="md:col-span-2 p-8 bg-gradient-to-br from-[#0D102B] via-[#13163B] to-[#1D1545] flex flex-col justify-between border-b md:border-b-0 md:border-r border-white/10">
            <div>
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-[#3867FF]/20 text-[#93C5FD] border border-[#3867FF]/35">
                LegalMateAI Platform
              </span>
              <h1 className="mt-5 font-display text-3xl font-extrabold text-white leading-tight">
                {forgotMode
                  ? "Reset Password"
                  : mode === "login"
                  ? "Welcome Back"
                  : "Create Account"}
              </h1>
              <p className="mt-3 text-sm text-[#A1A1B5] leading-relaxed">
                Your rights. Your knowledge. Your AI assistant.
              </p>
            </div>

            <div className="mt-8 space-y-3 text-xs text-[#CBD5E1]">
              <div className="p-3 rounded-xl bg-white/5 border border-white/10">
                <div className="font-semibold text-white">Isolated Workspace</div>
                <div className="text-[#A1A1B5] mt-0.5">
                  Your conversations, uploaded PDFs, and preferences remain private to your account.
                </div>
              </div>
              <div className="p-3 rounded-xl bg-white/5 border border-white/10">
                <div className="font-semibold text-white">Dual AI + Grounded RAG</div>
                <div className="text-[#A1A1B5] mt-0.5">
                  Gemini and local Ollama with verified clause-level citations.
                </div>
              </div>
            </div>
          </div>

          {/* Right Crisp White Form Surface */}
          <div className="md:col-span-3 bg-white text-[#080817] p-7 sm:p-9">
            <div className="flex items-center justify-between mb-6">
              <div>
                <h2 className="font-display text-2xl font-bold text-[#080817]">
                  {forgotMode
                    ? "Recover Account Access"
                    : mode === "login"
                    ? "Sign in to LegalMateAI"
                    : "Get started with LegalMateAI"}
                </h2>
                <p className="text-xs text-slate-500 mt-1">
                  {forgotMode
                    ? "Enter your email to generate a time-limited reset token."
                    : mode === "login"
                    ? "Access your dashboard, legal chatbot, and documents."
                    : "Create your secure workspace in seconds."}
                </p>
              </div>
            </div>

            {error && (
              <div className="mb-4 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-start gap-2">
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}

            {success && (
              <div className="mb-4 p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{success}</span>
              </div>
            )}

            {devTokenNotice && forgotMode && (
              <div className="mb-4 p-3 rounded-xl bg-[#F2EEFF] border border-[#8B5CF6]/30 text-xs text-slate-700">
                <div className="font-semibold text-[#2563EB]">Local Dev Reset Token:</div>
                <code className="block mt-1 font-mono bg-white px-2 py-1 rounded border border-slate-200 break-all">
                  {devTokenNotice}
                </code>
              </div>
            )}

            {/* Google OAuth Button */}
            {!forgotMode && (
              <>
                <button
                  type="button"
                  onClick={handleGoogleClick}
                  className="w-full py-2.5 px-4 rounded-xl btn-glossy-surface text-sm font-semibold text-slate-800 flex items-center justify-center gap-2.5"
                >
                  <GoogleIcon />
                  <span>{mode === "signup" ? "Sign up with Google" : "Continue with Google"}</span>
                </button>

                {showOauthNotice && !oauthStatus.configured && (
                  <div className="mt-3 p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900 space-y-1">
                    <div className="font-semibold">Google OAuth Requires Configuration</div>
                    <p>
                      Set{" "}
                      <code className="font-mono bg-white px-1 rounded">
                        {(oauthStatus.missing_env_vars || []).join(", ") ||
                          "GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET"}
                      </code>{" "}
                      in <code className="font-mono bg-white px-1 rounded">.env</code> and register redirect URI{" "}
                      <code className="font-mono bg-white px-1 rounded break-all">
                        {oauthStatus.redirect_uri || "http://localhost:8000/api/auth/google/callback"}
                      </code>{" "}
                      in Google Cloud Console.
                    </p>
                  </div>
                )}

                <div className="relative my-5">
                  <div className="absolute inset-0 flex items-center">
                    <div className="w-full border-t border-slate-200" />
                  </div>
                  <div className="relative flex justify-center text-xs">
                    <span className="px-3 bg-white text-slate-400 font-medium">or continue with email</span>
                  </div>
                </div>
              </>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              {mode === "signup" && !forgotMode && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1.5">Full Name</label>
                  <div className="relative">
                    <User className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      type="text"
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder="Alex Sharma"
                      className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-slate-300 text-sm focus:border-[#3867FF] focus:outline-none"
                    />
                  </div>
                </div>
              )}

              {(!forgotMode || resetStep === "request") && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1.5">Email Address</label>
                  <div className="relative">
                    <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="you@university.edu"
                      className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-slate-300 text-sm focus:border-[#3867FF] focus:outline-none"
                    />
                  </div>
                </div>
              )}

              {forgotMode && resetStep === "confirm" && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1.5">Reset Token</label>
                  <div className="relative">
                    <KeyRound className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      type="text"
                      required
                      value={resetToken}
                      onChange={(e) => setResetToken(e.target.value)}
                      placeholder="Paste reset token"
                      className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-slate-300 text-sm focus:border-[#3867FF] focus:outline-none"
                    />
                  </div>
                </div>
              )}

              {(!forgotMode || resetStep === "confirm") && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                    {forgotMode ? "New Password (min 8 chars)" : "Password"}
                  </label>
                  <div className="relative">
                    <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      type={showPassword ? "text" : "password"}
                      required
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="••••••••"
                      className="w-full pl-9 pr-10 py-2.5 rounded-xl border border-slate-300 text-sm focus:border-[#3867FF] focus:outline-none"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword((v) => !v)}
                      aria-label={showPassword ? "Hide password" : "Show password"}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700"
                    >
                      {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                    </button>
                  </div>
                </div>
              )}

              {(mode === "signup" || (forgotMode && resetStep === "confirm")) && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                    Confirm Password
                  </label>
                  <div className="relative">
                    <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      type={showPassword ? "text" : "password"}
                      required
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      placeholder="••••••••"
                      className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-slate-300 text-sm focus:border-[#3867FF] focus:outline-none"
                    />
                  </div>
                </div>
              )}

              {mode === "login" && !forgotMode && (
                <div className="flex items-center justify-between text-xs">
                  <label className="inline-flex items-center gap-2 cursor-pointer text-slate-600">
                    <input
                      type="checkbox"
                      checked={rememberMe}
                      onChange={(e) => setRememberMe(e.target.checked)}
                      className="rounded border-slate-300 text-[#3867FF] focus:ring-[#3867FF]"
                    />
                    Remember me for 30 days
                  </label>
                  <button
                    type="button"
                    onClick={() => {
                      setForgotMode(true);
                      setError("");
                      setSuccess("");
                    }}
                    className="font-semibold text-[#2563EB] hover:underline"
                  >
                    Forgot password?
                  </button>
                </div>
              )}

              {mode === "signup" && !forgotMode && (
                <label className="flex items-start gap-2.5 text-xs text-slate-600 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={acceptTerms}
                    onChange={(e) => setAcceptTerms(e.target.checked)}
                    className="mt-0.5 rounded border-slate-300 text-[#246BFD] focus:ring-[#246BFD]"
                  />
                  <span>
                    I accept the <strong>Terms &amp; Conditions</strong> and understand that LegalMateAI provides
                    general legal awareness for educational purposes, not professional legal advice.
                  </span>
                </label>
              )}

              <button
                type="submit"
                disabled={submitting}
                className="w-full btn-glossy py-2.5 px-4 rounded-xl text-sm font-semibold text-white inline-flex items-center justify-center gap-2 disabled:opacity-60"
              >
                <span>
                  {submitting
                    ? "Please wait..."
                    : forgotMode
                    ? resetStep === "request"
                      ? "Send Reset Instructions"
                      : "Update Password"
                    : mode === "login"
                    ? "Sign In"
                    : "Create Account"}
                </span>
                <ArrowRight className="w-4 h-4" />
              </button>
            </form>

            <div className="mt-6 text-center text-xs text-slate-500">
              {forgotMode ? (
                <button
                  type="button"
                  onClick={() => {
                    setForgotMode(false);
                    setResetStep("request");
                    setError("");
                    setSuccess("");
                  }}
                  className="font-semibold text-[#2563EB] hover:underline"
                >
                  ← Back to Sign In
                </button>
              ) : mode === "login" ? (
                <>
                  Don&apos;t have an account?{" "}
                  <Link to="/signup" className="font-semibold text-[#2563EB] hover:underline">
                    Create an account
                  </Link>
                </>
              ) : (
                <>
                  Already have an account?{" "}
                  <Link to="/login" className="font-semibold text-[#2563EB] hover:underline">
                    Sign in
                  </Link>
                </>
              )}
            </div>
          </div>
        </motion.div>
      </div>

      <div className="text-center text-xs text-[#A1A1B5] pb-5 px-4">
        LegalMateAI provides general legal information and awareness for educational purposes only.
      </div>
    </HeroBackdrop>
  );
}
