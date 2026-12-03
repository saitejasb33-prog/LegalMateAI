import React, { useCallback, useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  Bot,
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  Cpu,
  Eraser,
  FileCheck2,
  History,
  Loader2,
  Paperclip,
  Plus,
  RefreshCw,
  Scale,
  Send,
  Sparkles,
  Trash2,
  User as UserIcon,
  X,
} from "lucide-react";
import { WorkspaceShell } from "../components/WorkspaceShell";
import { useAuth } from "../context/AuthContext";
import { apiFetch, streamSSE } from "../lib/api";

const SUGGESTED_QUESTIONS = [
  "What are my consumer rights?",
  "What if my landlord refuses to return my deposit?",
  "How can I file a consumer complaint?",
  "What are my student grievance rights?",
  "Explain workplace leave policies.",
];

const CATEGORY_OPTIONS = [
  { key: "", label: "Auto-Detect Intent & Domain" },
  { key: "consumer_protection", label: "Consumer Rights" },
  { key: "tenant_rental", label: "Tenant Rights" },
  { key: "student_grievance", label: "Student Grievances" },
  { key: "workplace_leave", label: "Workplace Leave" },
];

function CitationCard({ cit }) {
  const [open, setOpen] = useState(false);
  const isVerified = cit.source_status === "verified_official";

  return (
    <div className="rounded-xl border border-slate-200 dark:border-white/10 bg-[#F7F6FC] dark:bg-white/5 overflow-hidden text-xs">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="w-full px-3.5 py-2.5 flex items-center justify-between gap-2 text-left hover:bg-[#F2EEFF] dark:hover:bg-white/10 transition-colors"
      >
        <div className="flex items-center gap-2 min-w-0">
          <FileCheck2 className="w-4 h-4 text-[#3867FF] shrink-0" />
          <span className="font-semibold truncate">
            [{cit.citation_id}] {cit.filename} · {cit.section_clause} · Page {cit.page_range || cit.page_number}
          </span>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <span
            className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
              isVerified
                ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                : "bg-amber-500/15 text-amber-700 dark:text-amber-300"
            }`}
          >
            {isVerified ? "Verified" : "Unverified Upload"} · {Number(cit.similarity || 0).toFixed(2)}
          </span>
          {open ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </div>
      </button>

      {open && (
        <div className="px-3.5 pb-3 pt-2 border-t border-slate-200/70 dark:border-white/10 space-y-1.5">
          {cit.heading && (
            <div className="text-[11px] font-semibold text-[#8B5CF6]">Heading: {cit.heading}</div>
          )}
          <div className="text-[11px] text-slate-500 dark:text-[#A1A1B5]">
            Metadata: {cit.metadata_complete ? "Complete" : "Incomplete (unnumbered passage)"}
          </div>
          <pre className="whitespace-pre-wrap font-mono text-[11px] p-2.5 rounded-lg bg-white dark:bg-[#080817] border border-slate-200 dark:border-white/10 text-slate-800 dark:text-slate-200 max-h-56 overflow-y-auto">
            {cit.full_text || cit.excerpt}
          </pre>
        </div>
      )}
    </div>
  );
}

export function ChatbotPage() {
  const { preferences } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const [conversations, setConversations] = useState([]);
  const [activeConvId, setActiveConvId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [categoryOverride, setCategoryOverride] = useState("");
  const [providerMode, setProviderMode] = useState(preferences?.default_provider_mode || "automatic");
  const [historyOpen, setHistoryOpen] = useState(false);

  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [streamText, setStreamText] = useState("");
  const [copiedId, setCopiedId] = useState("");
  const [error, setError] = useState("");
  const [attachStatus, setAttachStatus] = useState("");
  const [uploadingPdf, setUploadingPdf] = useState(false);

  const textareaRef = useRef(null);
  const fileInputRef = useRef(null);
  const bottomRef = useRef(null);
  const autoSentRef = useRef("");

  const loadConversations = useCallback(async () => {
    const res = await apiFetch("/api/conversations");
    setConversations(res.conversations || []);
    return res.conversations || [];
  }, []);

  const loadConversationMessages = useCallback(async (convId) => {
    if (!convId) {
      setMessages([]);
      return;
    }
    try {
      const res = await apiFetch(`/api/conversations/${convId}`);
      setMessages(res.conversation?.messages || []);
      if (res.conversation?.category_focus) {
        setCategoryOverride(res.conversation.category_focus);
      }
    } catch {
      setMessages([]);
    }
  }, []);

  // Auto-resize composer textarea
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [input]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamText, streaming]);

  // Handle initial route params (?id=..., ?domain=..., ?q=..., ?new=1)
  useEffect(() => {
    let active = true;
    const params = new URLSearchParams(location.search);
    const paramId = params.get("id");
    const paramDomain = params.get("domain");
    const paramQ = params.get("q");
    const paramNew = params.get("new");

    if (paramDomain) setCategoryOverride(paramDomain);

    (async () => {
      const list = await loadConversations();
      if (!active) return;

      if (paramNew === "1") {
        const created = await apiFetch("/api/conversations", {
          method: "POST",
          body: { title: "New Conversation", category_focus: paramDomain || null },
        });
        await loadConversations();
        setActiveConvId(created.conversation.id);
        setMessages([]);
        navigate("/chat", { replace: true });
        return;
      }

      if (paramId) {
        setActiveConvId(paramId);
        await loadConversationMessages(paramId);
      } else if (paramQ) {
        const created = await apiFetch("/api/conversations", {
          method: "POST",
          body: { title: "New Conversation", category_focus: paramDomain || null },
        });
        await loadConversations();
        setActiveConvId(created.conversation.id);
        setMessages([]);
        if (autoSentRef.current !== paramQ) {
          autoSentRef.current = paramQ;
          sendPrompt(paramQ, created.conversation.id, paramDomain || "");
        }
      } else if (list.length > 0 && !activeConvId) {
        setActiveConvId(list[0].id);
        await loadConversationMessages(list[0].id);
      }
    })();

    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [location.search]);

  const handleNewChat = async () => {
    const res = await apiFetch("/api/conversations", {
      method: "POST",
      body: { title: "New Conversation", category_focus: categoryOverride || null },
    });
    await loadConversations();
    setActiveConvId(res.conversation.id);
    setMessages([]);
    setError("");
    setHistoryOpen(false);
  };

  const handleSelectConversation = async (id) => {
    setActiveConvId(id);
    await loadConversationMessages(id);
    setError("");
    setHistoryOpen(false);
  };

  const handleDeleteConversation = async (e, id) => {
    e.stopPropagation();
    await apiFetch(`/api/conversations/${id}`, { method: "DELETE" });
    const remaining = await loadConversations();
    if (activeConvId === id) {
      if (remaining.length > 0) {
        setActiveConvId(remaining[0].id);
        await loadConversationMessages(remaining[0].id);
      } else {
        setActiveConvId(null);
        setMessages([]);
      }
    }
  };

  const handleClearChat = async () => {
    if (!activeConvId) return;
    await apiFetch(`/api/conversations/${activeConvId}/clear`, { method: "POST" });
    setMessages([]);
    await loadConversations();
  };

  const sendPrompt = async (promptText, forcedConvId = null, forcedCategory = null) => {
    const text = promptText.trim();
    if (!text || streaming) return;
    setError("");

    let targetConvId = forcedConvId || activeConvId;
    const catToUse = forcedCategory !== null ? forcedCategory : categoryOverride;

    if (!targetConvId) {
      const created = await apiFetch("/api/conversations", {
        method: "POST",
        body: { title: "New Conversation", category_focus: catToUse || null },
      });
      targetConvId = created.conversation.id;
      setActiveConvId(targetConvId);
    }

    const optimisticUserMsg = {
      id: `tmp_${Date.now()}`,
      role: "user",
      content: text,
      timestamp: new Date().toISOString(),
      metadata: {},
    };
    setMessages((prev) => [...prev, optimisticUserMsg]);
    setInput("");
    setStreaming(true);
    setStreamText("");

    try {
      await streamSSE(
        "/api/chat/stream",
        {
          conversation_id: targetConvId,
          message: text,
          category_override: catToUse || null,
          provider_mode_override: providerMode || null,
        },
        {
          onChunk: (partial) => setStreamText(partial),
          onDone: async (payload) => {
            setStreamText("");
            setStreaming(false);
            await loadConversationMessages(payload.conversation_id);
            await loadConversations();
          },
          onError: (err) => {
            setStreaming(false);
            setStreamText("");
            setError(err.message);
          },
        }
      );
    } catch (err) {
      setStreaming(false);
      setStreamText("");
      setError(err.message);
    }
  };

  const handleRegenerate = async () => {
    if (!activeConvId || streaming) return;
    setError("");
    setMessages((prev) => {
      if (prev.length && prev[prev.length - 1].role === "assistant") {
        return prev.slice(0, -1);
      }
      return prev;
    });
    setStreaming(true);
    setStreamText("");

    try {
      await streamSSE(
        "/api/chat/regenerate",
        {
          conversation_id: activeConvId,
          category_override: categoryOverride || null,
          provider_mode_override: providerMode || null,
        },
        {
          onChunk: (partial) => setStreamText(partial),
          onDone: async () => {
            setStreamText("");
            setStreaming(false);
            await loadConversationMessages(activeConvId);
          },
          onError: (err) => {
            setStreaming(false);
            setStreamText("");
            setError(err.message);
          },
        }
      );
    } catch (err) {
      setStreaming(false);
      setStreamText("");
      setError(err.message);
    }
  };

  const handleAttachPdf = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const targetCat = categoryOverride || "consumer_protection";
    setUploadingPdf(true);
    setError("");
    setAttachStatus(`Indexing "${file.name}" into ${targetCat.replace("_", " ")}...`);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("category", targetCat);
      fd.append("is_verified", "false");
      fd.append("verification_note", "Attached directly in AI Chatbot composer (unverified).");
      const res = await apiFetch("/api/documents/upload", { method: "POST", body: fd });
      setAttachStatus(
        `Indexed ${res.document.filename} (${res.document.clause_count} clauses) under ${targetCat.replace("_", " ")}`
      );
    } catch (err) {
      setAttachStatus("");
      setError(`PDF upload failed: ${err.message}`);
    } finally {
      setUploadingPdf(false);
      e.target.value = "";
    }
  };

  const handleCopy = async (id, text) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      setTimeout(() => setCopiedId(""), 1800);
    } catch {
      // clipboard fallback ignored
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendPrompt(input);
    }
  };

  return (
    <WorkspaceShell>
      <div className="h-[calc(100vh-12.5rem)] min-h-[480px] flex gap-4">
        {/* Conversation History Panel (Desktop) */}
        <div className="hidden md:flex flex-col w-64 shrink-0 card-surface overflow-hidden">
          <div className="p-3.5 border-b border-slate-200/80 dark:border-white/10 flex items-center justify-between gap-2">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-[#A1A1B5]">
              Conversations
            </span>
            <button
              type="button"
              onClick={handleNewChat}
              className="btn-primary-glow px-2.5 py-1.5 rounded-lg text-xs font-semibold text-white inline-flex items-center gap-1"
            >
              <Plus className="w-3.5 h-3.5" /> New
            </button>
          </div>
          <div className="flex-1 overflow-y-auto p-2 space-y-1">
            {conversations.length === 0 ? (
              <div className="p-4 text-xs text-slate-500 text-center">No chats yet.</div>
            ) : (
              conversations.map((c) => {
                const active = c.id === activeConvId;
                return (
                  <div
                    key={c.id}
                    onClick={() => handleSelectConversation(c.id)}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(e) => e.key === "Enter" && handleSelectConversation(c.id)}
                    className={`group px-3 py-2.5 rounded-xl text-xs cursor-pointer flex items-center justify-between gap-2 transition-colors ${
                      active
                        ? "bg-[#3867FF]/12 text-[#2563EB] dark:text-[#93C5FD] font-semibold"
                        : "hover:bg-[#F2EEFF] dark:hover:bg-white/5 text-slate-700 dark:text-slate-300"
                    }`}
                  >
                    <span className="truncate">{c.title}</span>
                    <button
                      type="button"
                      onClick={(e) => handleDeleteConversation(e, c.id)}
                      aria-label="Delete conversation"
                      className="opacity-0 group-hover:opacity-100 text-slate-400 hover:text-rose-500 p-0.5"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* Mobile History Drawer */}
        {historyOpen && (
          <div className="fixed inset-0 z-50 md:hidden flex">
            <div className="fixed inset-0 bg-black/50" onClick={() => setHistoryOpen(false)} />
            <div className="relative z-10 w-72 bg-white dark:bg-[#10122A] h-full p-4 flex flex-col">
              <div className="flex items-center justify-between mb-3">
                <span className="font-bold text-sm">Chat History</span>
                <button type="button" onClick={() => setHistoryOpen(false)}>
                  <X className="w-4 h-4" />
                </button>
              </div>
              <button
                type="button"
                onClick={handleNewChat}
                className="btn-primary-glow w-full py-2 rounded-xl text-xs font-semibold text-white mb-3"
              >
                + New Chat
              </button>
              <div className="flex-1 overflow-y-auto space-y-1">
                {conversations.map((c) => (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => handleSelectConversation(c.id)}
                    className={`w-full text-left px-3 py-2 rounded-xl text-xs ${
                      c.id === activeConvId ? "bg-[#3867FF]/15 font-semibold" : "hover:bg-slate-100 dark:hover:bg-white/5"
                    }`}
                  >
                    {c.title}
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* Main Distraction-Free Chat Workspace */}
        <div className="flex-1 min-w-0 card-surface flex flex-col overflow-hidden">
          {/* Chat Top Bar */}
          <div className="px-4 py-3 border-b border-slate-200/80 dark:border-white/10 flex flex-wrap items-center justify-between gap-2 bg-white/70 dark:bg-[#10122A]/80">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setHistoryOpen(true)}
                className="md:hidden p-1.5 rounded-lg border border-slate-200 dark:border-white/10"
                aria-label="Open chat history"
              >
                <History className="w-4 h-4" />
              </button>
              <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-[#3867FF] to-[#8B5CF6] text-white flex items-center justify-center">
                <Scale className="w-4 h-4" />
              </div>
              <div>
                <div className="text-sm font-bold leading-tight">LegalMateAI Assistant</div>
                <div className="text-[11px] text-slate-500 dark:text-[#A1A1B5]">
                  Gemini · Ollama · Clause-Grounded RAG
                </div>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <select
                value={categoryOverride}
                onChange={(e) => setCategoryOverride(e.target.value)}
                aria-label="Domain Focus"
                className="text-xs px-2.5 py-1.5 rounded-xl border border-slate-200 dark:border-white/15 bg-[#F7F6FC] dark:bg-white/5 focus:outline-none"
              >
                {CATEGORY_OPTIONS.map((opt) => (
                  <option key={opt.key} value={opt.key} className="text-slate-900">
                    {opt.label}
                  </option>
                ))}
              </select>

              <select
                value={providerMode}
                onChange={(e) => setProviderMode(e.target.value)}
                aria-label="AI Provider Mode"
                className="text-xs px-2.5 py-1.5 rounded-xl border border-slate-200 dark:border-white/15 bg-[#F7F6FC] dark:bg-white/5 focus:outline-none"
              >
                <option value="automatic" className="text-slate-900">Engine: Automatic</option>
                <option value="gemini" className="text-slate-900">Engine: Gemini</option>
                <option value="ollama" className="text-slate-900">Engine: Ollama</option>
              </select>

              <button
                type="button"
                onClick={handleClearChat}
                disabled={!messages.length || streaming}
                className="px-2.5 py-1.5 rounded-xl border border-slate-200 dark:border-white/15 text-xs font-medium hover:bg-slate-100 dark:hover:bg-white/10 disabled:opacity-40 inline-flex items-center gap-1"
              >
                <Eraser className="w-3.5 h-3.5" /> Clear
              </button>
            </div>
          </div>

          {/* Messages Scroll Area */}
          <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-5">
            {!messages.length && !streaming ? (
              <div className="max-w-2xl mx-auto py-6 text-center">
                <div className="w-14 h-14 mx-auto rounded-2xl bg-gradient-to-br from-[#3867FF] to-[#8B5CF6] text-white flex items-center justify-center shadow-glow">
                  <Sparkles className="w-7 h-7" />
                </div>
                <h2 className="mt-4 font-display text-2xl font-extrabold">
                  How can LegalMateAI help you today?
                </h2>
                <p className="mt-2 text-sm text-slate-500 dark:text-[#A1A1B5]">
                  Ask about consumer rights, rental deposits, student grievances, workplace leave, or any
                  everyday/educational question in English, Hindi, Kannada, Telugu, Punjabi, or Hinglish.
                </p>

                <div className="mt-6 grid sm:grid-cols-2 gap-2.5 text-left">
                  {SUGGESTED_QUESTIONS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => sendPrompt(q)}
                      className="p-3.5 rounded-2xl border border-slate-200/90 dark:border-white/10 bg-[#F7F6FC] dark:bg-white/5 hover:border-[#3867FF]/50 hover:bg-[#F2EEFF] dark:hover:bg-white/10 text-xs sm:text-sm font-medium transition-all"
                    >
                      “{q}”
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((msg, idx) => {
                const isUser = msg.role === "user";
                const meta = msg.metadata || {};
                const citations = Array.isArray(meta.citations) ? meta.citations : [];
                const isLastAssistant = !isUser && idx === messages.length - 1;

                return (
                  <motion.div
                    key={msg.id || idx}
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.22 }}
                    className={`flex gap-3 ${isUser ? "justify-end" : "justify-start"}`}
                  >
                    {!isUser && (
                      <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-[#3867FF] to-[#8B5CF6] text-white flex items-center justify-center shrink-0 mt-1">
                        <Bot className="w-4 h-4" />
                      </div>
                    )}

                    <div className={`max-w-[85%] sm:max-w-[78%] space-y-2 ${isUser ? "items-end" : ""}`}>
                      {!isUser && (meta.provider || meta.intent) && (
                        <div className="flex flex-wrap gap-1.5 text-[10px] font-semibold">
                          {meta.provider && (
                            <span className="px-2 py-0.5 rounded-full bg-[#3867FF]/12 text-[#2563EB] dark:text-[#93C5FD]">
                              {meta.provider}: {meta.model}
                            </span>
                          )}
                          {meta.intent && (
                            <span
                              className={`px-2 py-0.5 rounded-full ${
                                meta.corpus_verified
                                  ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                                  : "bg-[#8B5CF6]/15 text-[#7C3AED] dark:text-[#C4B5FD]"
                              }`}
                            >
                              {meta.intent}
                            </span>
                          )}
                          {meta.language_hint && (
                            <span className="px-2 py-0.5 rounded-full bg-slate-100 dark:bg-white/10 text-slate-600 dark:text-slate-300">
                              {meta.language_hint}
                            </span>
                          )}
                        </div>
                      )}

                      <div
                        className={`rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                          isUser
                            ? "bg-gradient-to-br from-[#3867FF] to-[#2563EB] text-white rounded-br-sm shadow-glow"
                            : "bg-[#F7F6FC] dark:bg-white/5 border border-slate-200/80 dark:border-white/10 rounded-bl-sm prose prose-sm dark:prose-invert max-w-none"
                        }`}
                      >
                        {isUser ? (
                          <div className="whitespace-pre-wrap">{msg.content}</div>
                        ) : (
                          <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.content}</ReactMarkdown>
                        )}
                      </div>

                      {!isUser && citations.length > 0 && (
                        <div className="space-y-1.5 pt-1">
                          {citations.map((cit, cIdx) => (
                            <CitationCard key={cit.citation_id || cIdx} cit={cit} />
                          ))}
                        </div>
                      )}

                      {!isUser && (
                        <div className="flex items-center gap-2 pt-0.5">
                          <button
                            type="button"
                            onClick={() => handleCopy(msg.id, msg.content)}
                            className="px-2.5 py-1 rounded-lg text-[11px] font-medium text-slate-500 hover:bg-slate-100 dark:hover:bg-white/10 inline-flex items-center gap-1"
                          >
                            {copiedId === msg.id ? (
                              <>
                                <Check className="w-3 h-3 text-emerald-500" /> Copied
                              </>
                            ) : (
                              <>
                                <Copy className="w-3 h-3" /> Copy
                              </>
                            )}
                          </button>

                          {isLastAssistant && !streaming && (
                            <button
                              type="button"
                              onClick={handleRegenerate}
                              className="px-2.5 py-1 rounded-lg text-[11px] font-medium text-slate-500 hover:bg-slate-100 dark:hover:bg-white/10 inline-flex items-center gap-1"
                            >
                              <RefreshCw className="w-3 h-3" /> Regenerate
                            </button>
                          )}
                        </div>
                      )}
                    </div>

                    {isUser && (
                      <div className="w-8 h-8 rounded-xl bg-slate-200 dark:bg-white/15 flex items-center justify-center shrink-0 mt-1">
                        <UserIcon className="w-4 h-4" />
                      </div>
                    )}
                  </motion.div>
                );
              })
            )}

            {/* Live Streaming Assistant Turn */}
            {streaming && (
              <div className="flex gap-3 justify-start">
                <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-[#3867FF] to-[#8B5CF6] text-white flex items-center justify-center shrink-0 mt-1">
                  <Bot className="w-4 h-4" />
                </div>
                <div className="max-w-[85%] sm:max-w-[78%] rounded-2xl rounded-bl-sm px-4 py-3 text-sm bg-[#F7F6FC] dark:bg-white/5 border border-[#3867FF]/30">
                  {streamText ? (
                    <div className="prose prose-sm dark:prose-invert max-w-none">
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>{streamText}</ReactMarkdown>
                    </div>
                  ) : (
                    <div className="inline-flex items-center gap-2 text-xs text-slate-500 dark:text-[#A1A1B5]">
                      <Loader2 className="w-4 h-4 animate-spin text-[#3867FF]" />
                      <span>Routing intent and verifying corpus evidence...</span>
                    </div>
                  )}
                </div>
              </div>
            )}

            {error && (
              <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-500/30 text-xs text-rose-700 dark:text-rose-300">
                {error}
              </div>
            )}

            <div ref={bottomRef} />
          </div>

          {/* Composer (right clearance prevents bottom-right FloatingNav from overlapping Send button) */}
          <div className="p-3 sm:p-4 pr-3 sm:pr-4 border-t border-slate-200/80 dark:border-white/10 bg-white/90 dark:bg-[#090D1B]">
            {attachStatus && (
              <div className="mb-2 px-3 py-1.5 rounded-xl bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-500/30 text-xs text-emerald-700 dark:text-emerald-300 flex items-center justify-between">
                <span>{attachStatus}</span>
                <button type="button" onClick={() => setAttachStatus("")}>
                  <X className="w-3.5 h-3.5" />
                </button>
              </div>
            )}

            <div className="flex items-end gap-2 rounded-2xl border border-slate-300/90 dark:border-[#246BFD]/30 bg-[#F4F7FF] dark:bg-[#070B18] px-3 py-2 focus-within:border-[#00F0FF]">
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,application/pdf"
                onChange={handleAttachPdf}
                className="hidden"
              />
              <button
                type="button"
                disabled={uploadingPdf || streaming}
                onClick={() => fileInputRef.current?.click()}
                title="Attach PDF to active category"
                className="btn-glossy-surface p-2 rounded-xl text-slate-500 hover:text-[#246BFD] shrink-0"
              >
                {uploadingPdf ? <Loader2 className="w-4 h-4 animate-spin" /> : <Paperclip className="w-4 h-4" />}
              </button>

              <textarea
                ref={textareaRef}
                rows={1}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Ask a legal rights or everyday question... (Enter to send, Shift+Enter for new line)"
                className="flex-1 bg-transparent resize-none text-sm py-1.5 focus:outline-none max-h-40"
              />

              <button
                type="button"
                disabled={!input.trim() || streaming}
                onClick={() => sendPrompt(input)}
                aria-label="Send message"
                className="btn-glossy p-2.5 rounded-xl text-white disabled:opacity-40 shrink-0"
              >
                <Send className="w-4 h-4" />
              </button>
            </div>

            <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-400 px-1">
              <span className="inline-flex items-center gap-1">
                <Cpu className="w-3 h-3" /> Active mode: <strong className="capitalize">{providerMode}</strong>
              </span>
              <span>Attach PDFs directly into {categoryOverride || "consumer_protection"}</span>
            </div>
          </div>
        </div>
      </div>
    </WorkspaceShell>
  );
}
