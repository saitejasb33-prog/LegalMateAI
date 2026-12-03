import React, { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  CheckCircle2,
  Cpu,
  Eye,
  EyeOff,
  FileText,
  KeyRound,
  LogOut,
  MessageSquareText,
  Palette,
  RefreshCw,
  Save,
  Trash2,
  User,
} from "lucide-react";
import { WorkspaceShell } from "../components/WorkspaceShell";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../lib/api";

export function SettingsPage() {
  const { user, meta, logout, setPreferences, applyThemeAndMotion } = useAuth();
  const navigate = useNavigate();

  const [loading, setLoading] = useState(true);
  const [aiSettings, setAiSettings] = useState(null);
  const [prefs, setPrefs] = useState(null);
  const [providers, setProviders] = useState({});

  const [geminiKey, setGeminiKey] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [geminiModels, setGeminiModels] = useState(meta.supported_gemini_models || []);
  const [ollamaModels, setOllamaModels] = useState([]);

  const [saving, setSaving] = useState(false);
  const [testingKey, setTestingKey] = useState(false);
  const [testingOllama, setTestingOllama] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const loadSettings = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiFetch("/api/settings");
      setAiSettings(res.ai_settings);
      setPrefs(res.preferences);
      setProviders(res.providers || {});
      if (res.providers?.gemini?.models?.length) {
        setGeminiModels(res.providers.gemini.models);
      }
      if (res.providers?.ollama?.models?.length) {
        setOllamaModels(res.providers.ollama.models);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSettings();
  }, [loadSettings]);

  const handleSaveAll = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    setMessage("");
    try {
      const res = await apiFetch("/api/settings", {
        method: "PUT",
        body: {
          ...aiSettings,
          ...prefs,
        },
      });
      setAiSettings(res.ai_settings);
      setPrefs(res.preferences);
      setPreferences(res.preferences);
      applyThemeAndMotion(res.preferences);
      setMessage("Settings saved and applied across LegalMateAI.");
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const handleValidateGeminiKey = async () => {
    if (!geminiKey.trim()) {
      setError("Enter a Gemini API key first.");
      return;
    }
    setTestingKey(true);
    setError("");
    setMessage("");
    try {
      const res = await apiFetch("/api/settings/gemini-key", {
        method: "POST",
        body: { api_key: geminiKey },
      });
      if (res.available) {
        setMessage(res.message);
        if (res.models?.length) setGeminiModels(res.models);
        setGeminiKey("");
        await loadSettings();
      } else {
        setError(res.message);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setTestingKey(false);
    }
  };

  const handleRemoveGeminiKey = async () => {
    await apiFetch("/api/settings/gemini-key", { method: "DELETE" });
    setMessage("Saved Gemini API key removed.");
    await loadSettings();
  };

  const handleTestOllama = async () => {
    setTestingOllama(true);
    setError("");
    setMessage("");
    try {
      const res = await apiFetch("/api/settings/ollama/test", {
        method: "POST",
        body: { base_url: aiSettings?.ollama_base_url },
      });
      if (res.available) {
        setMessage(res.message);
        setOllamaModels(res.models || []);
        await loadSettings();
      } else {
        setError(res.message);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setTestingOllama(false);
    }
  };

  const handleClearAllChats = async () => {
    const res = await apiFetch("/api/conversations", { method: "DELETE" });
    setMessage(`Deleted ${res.removed} saved conversation(s).`);
  };

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  if (loading || !aiSettings || !prefs) {
    return (
      <WorkspaceShell>
        <div className="card-surface p-8 text-sm text-slate-500">Loading settings...</div>
      </WorkspaceShell>
    );
  }

  return (
    <WorkspaceShell>
      <form onSubmit={handleSaveAll} className="max-w-5xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="font-display text-2xl sm:text-3xl font-extrabold">Settings</h1>
            <p className="text-sm text-slate-500 dark:text-[#A1A1B5] mt-1">
              Configure AI providers, appearance, chat preferences, and document indexing.
            </p>
          </div>
          <button
            type="submit"
            disabled={saving}
            className="btn-primary-glow px-5 py-2.5 rounded-xl text-sm font-semibold text-white inline-flex items-center gap-2 disabled:opacity-50"
          >
            <Save className="w-4 h-4" />
            <span>{saving ? "Saving..." : "Save All Settings"}</span>
          </button>
        </div>

        {message && (
          <div className="p-3.5 rounded-xl bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-500/30 text-xs sm:text-sm text-emerald-700 dark:text-emerald-300 flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{message}</span>
          </div>
        )}
        {error && (
          <div className="p-3.5 rounded-xl bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-500/30 text-xs sm:text-sm text-rose-700 dark:text-rose-300">
            {error}
          </div>
        )}

        {/* Section 1: Account */}
        <div className="card-surface p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#3867FF]/12 text-[#3867FF] flex items-center justify-center">
              <User className="w-5 h-5" />
            </div>
            <div>
              <div className="font-display font-bold">Account ({user?.email})</div>
              <div className="text-xs text-slate-500 dark:text-[#A1A1B5]">
                Signed in via {user?.auth_provider} · Manage profile &amp; password
              </div>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Link
              to="/profile"
              className="px-3.5 py-2 rounded-xl border border-slate-200 dark:border-white/15 text-xs font-semibold hover:border-[#3867FF]"
            >
              Manage Profile &amp; Password
            </Link>
            <button
              type="button"
              onClick={handleLogout}
              className="px-3.5 py-2 rounded-xl border border-rose-200 dark:border-rose-500/30 text-xs font-semibold text-rose-600 dark:text-rose-300 inline-flex items-center gap-1"
            >
              <LogOut className="w-3.5 h-3.5" /> Logout
            </button>
          </div>
        </div>

        {/* Section 2: AI Configuration */}
        <div className="grid md:grid-cols-2 gap-6">
          <div className="card-surface p-6 space-y-4">
            <div className="flex items-center justify-between">
              <div className="font-display font-bold text-lg flex items-center gap-2">
                <KeyRound className="w-5 h-5 text-[#3867FF]" /> Google Gemini API
              </div>
              <span
                className={`text-[11px] font-semibold px-2.5 py-0.5 rounded-full ${
                  providers.gemini?.available
                    ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                    : "bg-amber-500/15 text-amber-700 dark:text-amber-300"
                }`}
              >
                {aiSettings.gemini_key_masked}
              </span>
            </div>
            <p className="text-xs text-slate-500 dark:text-[#A1A1B5]">
              Obtain a key at{" "}
              <a
                href="https://aistudio.google.com/apikey"
                target="_blank"
                rel="noreferrer"
                className="text-[#3867FF] underline"
              >
                Google AI Studio
              </a>
              . Keys remain encrypted/stored server-side in <code className="font-mono">.env</code>.
            </p>
            <div className="relative">
              <input
                type={showKey ? "text" : "password"}
                value={geminiKey}
                onChange={(e) => setGeminiKey(e.target.value)}
                placeholder="Paste new Gemini API key..."
                className="w-full pl-3 pr-10 py-2 rounded-xl border border-slate-200 dark:border-white/15 bg-[#F7F6FC] dark:bg-[#080817] text-sm"
              />
              <button
                type="button"
                onClick={() => setShowKey((v) => !v)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400"
                aria-label="Toggle API key visibility"
              >
                {showKey ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={handleValidateGeminiKey}
                disabled={testingKey}
                className="btn-primary-glow px-3.5 py-2 rounded-xl text-xs font-semibold text-white"
              >
                {testingKey ? "Validating..." : "Validate & Save Key"}
              </button>
              <button
                type="button"
                onClick={handleRemoveGeminiKey}
                disabled={!aiSettings.gemini_configured}
                className="px-3.5 py-2 rounded-xl border border-slate-200 dark:border-white/15 text-xs font-semibold disabled:opacity-40"
              >
                Remove Key
              </button>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Preferred Gemini Model</label>
              <select
                value={aiSettings.gemini_model}
                onChange={(e) => setAiSettings({ ...aiSettings, gemini_model: e.target.value })}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-white/15 bg-[#F7F6FC] dark:bg-[#080817] text-sm"
              >
                {geminiModels.map((m) => (
                  <option key={m} value={m} className="text-slate-900">
                    {m}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="card-surface p-6 space-y-4">
            <div className="flex items-center justify-between">
              <div className="font-display font-bold text-lg flex items-center gap-2">
                <Cpu className="w-5 h-5 text-[#8B5CF6]" /> Local Ollama
              </div>
              <span
                className={`text-[11px] font-semibold px-2.5 py-0.5 rounded-full ${
                  providers.ollama?.available
                    ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                    : "bg-slate-200 dark:bg-white/10 text-slate-600 dark:text-slate-300"
                }`}
              >
                {providers.ollama?.available ? "Connected" : "Offline"}
              </span>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Ollama Server URL</label>
              <input
                type="url"
                value={aiSettings.ollama_base_url}
                onChange={(e) => setAiSettings({ ...aiSettings, ollama_base_url: e.target.value })}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-white/15 bg-[#F7F6FC] dark:bg-[#080817] text-sm"
              />
            </div>
            <button
              type="button"
              onClick={handleTestOllama}
              disabled={testingOllama}
              className="px-3.5 py-2 rounded-xl border border-slate-200 dark:border-white/15 text-xs font-semibold hover:border-[#8B5CF6] inline-flex items-center gap-1.5"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${testingOllama ? "animate-spin" : ""}`} />
              {testingOllama ? "Testing..." : "Test Connection & Discover Models"}
            </button>
            <div>
              <label className="block text-xs font-semibold mb-1">Discovered Ollama Chat Model</label>
              <select
                value={aiSettings.ollama_model}
                onChange={(e) => setAiSettings({ ...aiSettings, ollama_model: e.target.value })}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-white/15 bg-[#F7F6FC] dark:bg-[#080817] text-sm"
              >
                {ollamaModels.length ? (
                  ollamaModels.map((m) => (
                    <option key={m} value={m} className="text-slate-900">
                      {m}
                    </option>
                  ))
                ) : (
                  <option value={aiSettings.ollama_model || ""} className="text-slate-900">
                    {aiSettings.ollama_model || "No chat models discovered"}
                  </option>
                )}
              </select>
            </div>
          </div>
        </div>

        {/* Section 3: Appearance & Chat Preferences */}
        <div className="grid md:grid-cols-2 gap-6">
          <div className="card-surface p-6 space-y-4">
            <div className="font-display font-bold text-lg flex items-center gap-2">
              <Palette className="w-5 h-5 text-[#3867FF]" /> Appearance &amp; Motion
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Theme Mode</label>
              <div className="grid grid-cols-2 gap-2">
                {["light", "dark"].map((t) => (
                  <button
                    key={t}
                    type="button"
                    onClick={() => setPrefs({ ...prefs, theme: t })}
                    className={`py-2 rounded-xl text-xs font-semibold capitalize border ${
                      prefs.theme === t
                        ? "border-[#3867FF] bg-[#3867FF]/12 text-[#2563EB] dark:text-[#93C5FD]"
                        : "border-slate-200 dark:border-white/15"
                    }`}
                  >
                    {t} Mode
                  </button>
                ))}
              </div>
            </div>
            <label className="flex items-center gap-2 text-xs font-medium cursor-pointer">
              <input
                type="checkbox"
                checked={prefs.animations_enabled}
                onChange={(e) => setPrefs({ ...prefs, animations_enabled: e.target.checked })}
                className="rounded text-[#3867FF]"
              />
              Enable smooth UI animations &amp; ambient particle effects
            </label>
            <label className="flex items-center gap-2 text-xs font-medium cursor-pointer">
              <input
                type="checkbox"
                checked={prefs.reduced_motion}
                onChange={(e) => setPrefs({ ...prefs, reduced_motion: e.target.checked })}
                className="rounded text-[#3867FF]"
              />
              Force reduced motion accessibility mode
            </label>
          </div>

          <div className="card-surface p-6 space-y-4">
            <div className="font-display font-bold text-lg flex items-center gap-2">
              <MessageSquareText className="w-5 h-5 text-[#8B5CF6]" /> Chat Preferences
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Default AI Provider Mode</label>
              <select
                value={prefs.default_provider_mode}
                onChange={(e) => {
                  setPrefs({ ...prefs, default_provider_mode: e.target.value });
                  setAiSettings({ ...aiSettings, provider_mode: e.target.value });
                }}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-white/15 bg-[#F7F6FC] dark:bg-[#080817] text-sm"
              >
                <option value="automatic" className="text-slate-900">Automatic (Prefer Gemini, fallback Ollama)</option>
                <option value="gemini" className="text-slate-900">Gemini Only</option>
                <option value="ollama" className="text-slate-900">Ollama Only</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Preferred Response Language</label>
              <select
                value={prefs.preferred_language}
                onChange={(e) => setPrefs({ ...prefs, preferred_language: e.target.value })}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-white/15 bg-[#F7F6FC] dark:bg-[#080817] text-sm"
              >
                {["Auto-detect", "English", "Hindi", "Kannada", "Telugu", "Punjabi", "Hinglish"].map((l) => (
                  <option key={l} value={l} className="text-slate-900">
                    {l}
                  </option>
                ))}
              </select>
            </div>
            <button
              type="button"
              onClick={handleClearAllChats}
              className="px-3.5 py-2 rounded-xl border border-rose-200 dark:border-rose-500/30 text-xs font-semibold text-rose-600 dark:text-rose-300 inline-flex items-center gap-1.5"
            >
              <Trash2 className="w-3.5 h-3.5" /> Clear My Conversation History
            </button>
          </div>
        </div>

        {/* Section 4: Documents & RAG */}
        <div className="card-surface p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="font-display font-bold text-lg flex items-center gap-2">
              <FileText className="w-5 h-5 text-[#3867FF]" /> Document &amp; RAG Configuration
            </div>
            <Link to="/library" className="text-xs font-semibold text-[#3867FF] hover:underline">
              Open Document Library →
            </Link>
          </div>
          <div className="grid md:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold mb-1">Embedding Model</label>
              <input
                type="text"
                value={aiSettings.embedding_model}
                onChange={(e) => setAiSettings({ ...aiSettings, embedding_model: e.target.value })}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-white/15 bg-[#F7F6FC] dark:bg-[#080817] text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">
                Confidence Threshold ({aiSettings.similarity_threshold})
              </label>
              <input
                type="range"
                min="0.10"
                max="0.80"
                step="0.02"
                value={aiSettings.similarity_threshold}
                onChange={(e) =>
                  setAiSettings({ ...aiSettings, similarity_threshold: parseFloat(e.target.value) })
                }
                className="w-full accent-[#3867FF]"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Top-K Retrieved Clauses ({aiSettings.top_k})</label>
              <input
                type="range"
                min="1"
                max="10"
                step="1"
                value={aiSettings.top_k}
                onChange={(e) => setAiSettings({ ...aiSettings, top_k: parseInt(e.target.value, 10) })}
                className="w-full accent-[#8B5CF6]"
              />
            </div>
          </div>
          <label className="flex items-center gap-2 text-xs font-medium cursor-pointer">
            <input
              type="checkbox"
              checked={aiSettings.allow_cloud_doc_context}
              onChange={(e) => setAiSettings({ ...aiSettings, allow_cloud_doc_context: e.target.checked })}
              className="rounded text-[#3867FF]"
            />
            Allow sending retrieved local document excerpts to cloud Gemini when Gemini is active
          </label>
        </div>
      </form>
    </WorkspaceShell>
  );
}
