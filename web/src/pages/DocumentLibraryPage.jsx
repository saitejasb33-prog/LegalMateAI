import React, { useCallback, useEffect, useState } from "react";
import {
  CheckCircle2,
  Eye,
  FileText,
  RefreshCw,
  Search,
  ShieldAlert,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { WorkspaceShell } from "../components/WorkspaceShell";
import { apiFetch } from "../lib/api";

const CATEGORIES = [
  { key: "consumer_protection", label: "Consumer Rights" },
  { key: "tenant_rental", label: "Tenant Rights" },
  { key: "student_grievance", label: "Student Grievances" },
  { key: "workplace_leave", label: "Workplace Leave" },
];

export function DocumentLibraryPage() {
  const [docs, setDocs] = useState([]);
  const [summary, setSummary] = useState({});
  const [filterCat, setFilterCat] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [loading, setLoading] = useState(true);

  const [file, setFile] = useState(null);
  const [uploadCat, setUploadCat] = useState("consumer_protection");
  const [isVerified, setIsVerified] = useState(false);
  const [verNote, setVerNote] = useState("");
  const [uploading, setUploading] = useState(false);

  const [inspectedDoc, setInspectedDoc] = useState(null);
  const [inspectedClauses, setInspectedClauses] = useState([]);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const loadDocs = useCallback(async () => {
    setLoading(true);
    try {
      const qs = filterCat ? `?category=${encodeURIComponent(filterCat)}` : "";
      const res = await apiFetch(`/api/documents${qs}`);
      setDocs(res.documents || []);
      setSummary(res.summary || {});
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [filterCat]);

  useEffect(() => {
    loadDocs();
  }, [loadDocs]);

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    setError("");
    setMessage("");
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("category", uploadCat);
      fd.append("is_verified", String(isVerified));
      fd.append("verification_note", verNote);
      const res = await apiFetch("/api/documents/upload", { method: "POST", body: fd });
      setMessage(
        `Indexed "${res.document.filename}" (${res.document.page_count} page(s), ${res.document.clause_count} clause chunks).`
      );
      setFile(null);
      setVerNote("");
      setIsVerified(false);
      await loadDocs();
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  const handleInspect = async (docId) => {
    try {
      const res = await apiFetch(`/api/documents/${docId}/clauses`);
      setInspectedDoc(res.document);
      setInspectedClauses(res.clauses || []);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleReindex = async (docId) => {
    setError("");
    try {
      await apiFetch(`/api/documents/${docId}/reindex`, { method: "POST" });
      setMessage("Document re-indexed and ChromaDB vectors synchronized.");
      await loadDocs();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleToggleVerify = async (doc) => {
    setError("");
    try {
      const nextVer = doc.source_status !== "verified_official";
      await apiFetch(`/api/documents/${doc.doc_id}/verify`, {
        method: "POST",
        body: { is_verified: nextVer, verification_note: doc.verification_note || "" },
      });
      await loadDocs();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleDelete = async (docId) => {
    setError("");
    try {
      await apiFetch(`/api/documents/${docId}`, { method: "DELETE" });
      setMessage("Document and its ChromaDB vector records deleted.");
      if (inspectedDoc?.doc_id === docId) {
        setInspectedDoc(null);
      }
      await loadDocs();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <WorkspaceShell>
      <div className="space-y-6">
        <div>
          <h1 className="font-display text-2xl sm:text-3xl font-extrabold">Document Library</h1>
          <p className="text-sm text-slate-500 dark:text-[#A1A1B5] mt-1">
            Private to your account. Upload legal or policy PDFs to enable exact clause-level citations.
          </p>
        </div>

        {/* Category Readiness Summary */}
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {CATEGORIES.map((c) => {
            const st = summary[c.key] || { documents: 0, verified_documents: 0, clauses: 0 };
            return (
              <div key={c.key} className="card-surface p-4">
                <div className="text-xs font-semibold text-slate-500 dark:text-[#A1A1B5]">{c.label}</div>
                <div className="mt-1 font-display text-2xl font-extrabold">{st.documents} PDF(s)</div>
                <div className="mt-1 text-xs text-slate-500 dark:text-[#A1A1B5]">
                  {st.documents === 0
                    ? "Empty corpus"
                    : `${st.clauses} clauses · ${st.verified_documents} verified`}
                </div>
              </div>
            );
          })}
        </div>

        {message && (
          <div className="p-3.5 rounded-xl bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-500/30 text-xs sm:text-sm text-emerald-800 dark:text-emerald-200">
            {message}
          </div>
        )}
        {error && (
          <div className="p-3.5 rounded-xl bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-500/30 text-xs sm:text-sm text-rose-700 dark:text-rose-300">
            {error}
          </div>
        )}

        {/* Upload Form */}
        <form onSubmit={handleUpload} className="card-surface p-6 space-y-4">
          <div className="font-display font-bold text-lg flex items-center gap-2">
            <Upload className="w-5 h-5 text-[#3867FF]" />
            <span>Upload &amp; Index Legal PDF</span>
          </div>
          <div className="grid md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold mb-1.5">Select PDF File (max 25 MB)</label>
              <input
                type="file"
                accept=".pdf,application/pdf"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="w-full text-xs file:mr-3 file:py-2 file:px-4 file:rounded-xl file:border-0 file:text-xs file:font-semibold file:bg-[#3867FF]/12 file:text-[#2563EB] hover:file:bg-[#3867FF]/20"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Legal Category</label>
              <select
                value={uploadCat}
                onChange={(e) => setUploadCat(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-white/15 bg-[#F7F6FC] dark:bg-[#080817] text-sm"
              >
                {CATEGORIES.map((c) => (
                  <option key={c.key} value={c.key} className="text-slate-900">
                    {c.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid md:grid-cols-2 gap-4 items-center">
            <label className="inline-flex items-center gap-2 text-xs font-medium cursor-pointer">
              <input
                type="checkbox"
                checked={isVerified}
                onChange={(e) => setIsVerified(e.target.checked)}
                className="rounded border-slate-300 text-[#3867FF]"
              />
              Mark as Verified Official Source (jurisdiction, issuing authority &amp; currency checked)
            </label>
            <input
              type="text"
              value={verNote}
              onChange={(e) => setVerNote(e.target.value)}
              placeholder="Verification note (e.g., Central Act 2019 / Policy Rev 2025)"
              className="px-3 py-2 rounded-xl border border-slate-200 dark:border-white/15 bg-[#F7F6FC] dark:bg-[#080817] text-xs"
            />
          </div>

          <button
            type="submit"
            disabled={!file || uploading}
            className="btn-glossy px-5 py-2.5 rounded-xl text-sm font-semibold text-white disabled:opacity-50"
          >
            {uploading ? "Extracting & Indexing..." : "Ingest & Index PDF"}
          </button>
        </form>

        {/* Document List with Search */}
        <div className="card-surface p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="font-display font-bold text-lg">Indexed Documents ({docs.length})</h2>
            <div className="flex flex-wrap items-center gap-2">
              <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl border border-slate-200 dark:border-white/15 bg-[#F4F7FF] dark:bg-[#070B18]">
                <Search className="w-3.5 h-3.5 text-slate-400" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search filename or ID..."
                  className="bg-transparent text-xs focus:outline-none w-40 sm:w-52"
                />
              </div>
              <select
                value={filterCat}
                onChange={(e) => setFilterCat(e.target.value)}
                className="text-xs px-3 py-1.5 rounded-xl border border-slate-200 dark:border-white/15 bg-[#F4F7FF] dark:bg-[#070B18]"
              >
                <option value="" className="text-slate-900">All Categories</option>
                {CATEGORIES.map((c) => (
                  <option key={c.key} value={c.key} className="text-slate-900">
                    {c.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {loading ? (
            <div className="text-sm text-slate-500">Loading documents...</div>
          ) : !docs.length ? (
            <div className="p-6 rounded-2xl bg-[#F4F7FF] dark:bg-white/5 text-center text-sm text-slate-500">
              No PDFs indexed in this view yet.
            </div>
          ) : (
            <div className="space-y-3">
              {docs
                .filter((d) => {
                  const q = searchQuery.trim().toLowerCase();
                  if (!q) return true;
                  return (
                    d.filename.toLowerCase().includes(q) ||
                    d.doc_id.toLowerCase().includes(q) ||
                    d.category.toLowerCase().includes(q)
                  );
                })
                .map((doc) => {
                const verified = doc.source_status === "verified_official";
                const isSystemDefault = Boolean(doc.is_system_default);
                return (
                  <div
                    key={doc.doc_id}
                    className="p-4 rounded-2xl border border-slate-200/80 dark:border-white/10 bg-[#F7F6FC] dark:bg-white/5 flex flex-col lg:flex-row lg:items-center justify-between gap-4"
                  >
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <FileText className="w-4 h-4 text-[#3867FF]" />
                        <span className="font-semibold text-sm">{doc.filename}</span>
                        <span className="text-[11px] px-2 py-0.5 rounded-full bg-white dark:bg-white/10 border border-slate-200 dark:border-white/10">
                          {doc.category}
                        </span>
                        {isSystemDefault && (
                          <span className="text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-cyan-500/15 text-cyan-700 dark:text-cyan-300 border border-cyan-400/30">
                            Default Corpus
                          </span>
                        )}
                        <span
                          className={`inline-flex items-center gap-1 text-[11px] font-semibold px-2.5 py-0.5 rounded-full ${
                            verified
                              ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                              : "bg-amber-500/15 text-amber-700 dark:text-amber-300"
                          }`}
                        >
                          {verified ? <CheckCircle2 className="w-3 h-3" /> : <ShieldAlert className="w-3 h-3" />}
                          {verified ? "Verified Official" : "User-Uploaded (Unverified)"}
                        </span>
                      </div>
                      <div className="text-xs text-slate-500 dark:text-[#A1A1B5]">
                        Pages: {doc.page_count} · Clauses: {doc.clause_count} · ID: {doc.doc_id}
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        onClick={() => handleInspect(doc.doc_id)}
                        className="px-3 py-1.5 rounded-xl text-xs font-semibold border border-slate-200 dark:border-white/15 bg-white dark:bg-white/5 hover:border-[#3867FF] inline-flex items-center gap-1"
                      >
                        <Eye className="w-3.5 h-3.5" /> Inspect Clauses
                      </button>
                      {isSystemDefault ? (
                        <span className="px-3 py-1.5 rounded-xl text-xs font-medium text-slate-500 dark:text-slate-400 border border-slate-200/60 dark:border-white/10">
                          Shared Read-Only
                        </span>
                      ) : (
                        <>
                          <button
                            type="button"
                            onClick={() => handleToggleVerify(doc)}
                            className="px-3 py-1.5 rounded-xl text-xs font-semibold border border-slate-200 dark:border-white/15 bg-white dark:bg-white/5 hover:border-[#8B5CF6]"
                          >
                            {verified ? "Mark Unverified" : "Verify Source"}
                          </button>
                          <button
                            type="button"
                            onClick={() => handleReindex(doc.doc_id)}
                            className="px-3 py-1.5 rounded-xl text-xs font-semibold border border-slate-200 dark:border-white/15 bg-white dark:bg-white/5 inline-flex items-center gap-1"
                          >
                            <RefreshCw className="w-3.5 h-3.5" /> Re-index
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDelete(doc.doc_id)}
                            className="px-3 py-1.5 rounded-xl text-xs font-semibold border border-rose-200 dark:border-rose-500/30 text-rose-600 dark:text-rose-300 hover:bg-rose-50 dark:hover:bg-rose-950/30 inline-flex items-center gap-1"
                          >
                            <Trash2 className="w-3.5 h-3.5" /> Delete
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Clause Inspector Drawer/Card */}
        {inspectedDoc && (
          <div className="card-surface p-6 space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="font-display font-bold text-lg">
                  Extracted Clauses — {inspectedDoc.filename}
                </h3>
                <p className="text-xs text-slate-500">
                  Showing {inspectedClauses.length} chunk(s) stored in ChromaDB
                </p>
              </div>
              <button
                type="button"
                onClick={() => setInspectedDoc(null)}
                className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-white/10"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="space-y-3 max-h-96 overflow-y-auto pr-1">
              {inspectedClauses.map((cl) => (
                <div
                  key={cl.chunk_id}
                  className="p-3.5 rounded-xl bg-[#F7F6FC] dark:bg-white/5 border border-slate-200 dark:border-white/10 text-xs"
                >
                  <div className="font-semibold text-[#2563EB] dark:text-[#93C5FD]">
                    {cl.section_clause} · Page {cl.page_range || cl.page_number} · Metadata:{" "}
                    {cl.metadata_complete ? "Complete" : "Incomplete"}
                  </div>
                  {cl.heading && <div className="text-[11px] text-slate-500 mt-0.5">{cl.heading}</div>}
                  <pre className="mt-2 whitespace-pre-wrap font-mono text-[11px] text-slate-700 dark:text-slate-200">
                    {cl.text}
                  </pre>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </WorkspaceShell>
  );
}
