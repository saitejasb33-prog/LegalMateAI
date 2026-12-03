import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Calendar, CheckCircle2, KeyRound, LogOut, Mail, Shield, User } from "lucide-react";
import { WorkspaceShell } from "../components/WorkspaceShell";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../lib/api";

export function ProfilePage() {
  const { user, setUser, logout } = useAuth();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState(user?.full_name || "");
  const [avatarUrl, setAvatarUrl] = useState(user?.avatar_url || "");
  const [savingProfile, setSavingProfile] = useState(false);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [savingPassword, setSavingPassword] = useState(false);

  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const initials = (user?.full_name || "U")
    .split(" ")
    .map((p) => p[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSavingProfile(true);
    setError("");
    setMessage("");
    try {
      const res = await apiFetch("/api/profile", {
        method: "PUT",
        body: { full_name: fullName, avatar_url: avatarUrl },
      });
      setUser(res.user);
      setMessage("Profile updated successfully.");
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingProfile(false);
    }
  };

  const handleChangePassword = async (e) => {
    e.preventDefault();
    setSavingPassword(true);
    setError("");
    setMessage("");
    try {
      const res = await apiFetch("/api/profile/change-password", {
        method: "POST",
        body: {
          current_password: currentPassword,
          new_password: newPassword,
          confirm_password: confirmPassword,
        },
      });
      setMessage(res.message);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingPassword(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <WorkspaceShell>
      <div className="max-w-4xl space-y-6">
        <div className="card-surface p-6 sm:p-8 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            {user?.avatar_url ? (
              <img
                src={user.avatar_url}
                alt={user.full_name}
                className="w-16 h-16 rounded-2xl object-cover shadow-glow"
              />
            ) : (
              <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-[#3867FF] to-[#8B5CF6] text-white font-display text-2xl font-extrabold flex items-center justify-center shadow-glow">
                {initials}
              </div>
            )}
            <div>
              <h1 className="font-display text-2xl font-extrabold">{user?.full_name}</h1>
              <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500 dark:text-[#A1A1B5] mt-1">
                <span className="inline-flex items-center gap-1">
                  <Mail className="w-3.5 h-3.5" /> {user?.email}
                </span>
                <span className="inline-flex items-center gap-1 capitalize">
                  <Shield className="w-3.5 h-3.5 text-[#3867FF]" /> Auth: {user?.auth_provider}
                </span>
                <span className="inline-flex items-center gap-1">
                  <Calendar className="w-3.5 h-3.5" /> Joined {user?.created_at?.slice(0, 10)}
                </span>
              </div>
            </div>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="px-4 py-2 rounded-xl border border-rose-200 dark:border-rose-500/30 text-rose-600 dark:text-rose-300 text-xs font-semibold hover:bg-rose-50 dark:hover:bg-rose-950/30 inline-flex items-center gap-1.5 self-start sm:self-auto"
          >
            <LogOut className="w-4 h-4" /> Logout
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

        <div className="grid md:grid-cols-2 gap-6">
          <form onSubmit={handleSaveProfile} className="card-surface p-6 space-y-4">
            <div className="font-display font-bold text-lg flex items-center gap-2">
              <User className="w-5 h-5 text-[#3867FF]" /> Edit Profile
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Full Name</label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-white/15 bg-[#F7F6FC] dark:bg-[#080817] text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Avatar URL (optional)</label>
              <input
                type="url"
                value={avatarUrl}
                onChange={(e) => setAvatarUrl(e.target.value)}
                placeholder="https://..."
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-white/15 bg-[#F7F6FC] dark:bg-[#080817] text-sm"
              />
            </div>
            <button
              type="submit"
              disabled={savingProfile}
              className="btn-primary-glow px-5 py-2.5 rounded-xl text-sm font-semibold text-white disabled:opacity-50"
            >
              {savingProfile ? "Saving..." : "Save Profile"}
            </button>
          </form>

          <form onSubmit={handleChangePassword} className="card-surface p-6 space-y-4">
            <div className="font-display font-bold text-lg flex items-center gap-2">
              <KeyRound className="w-5 h-5 text-[#8B5CF6]" /> Change Password
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">
                Current Password {user?.auth_provider === "google" ? "(leave blank if setting first password)" : ""}
              </label>
              <input
                type="password"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-white/15 bg-[#F7F6FC] dark:bg-[#080817] text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">New Password (min 8 chars)</label>
              <input
                type="password"
                required
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-white/15 bg-[#F7F6FC] dark:bg-[#080817] text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Confirm New Password</label>
              <input
                type="password"
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-white/15 bg-[#F7F6FC] dark:bg-[#080817] text-sm"
              />
            </div>
            <button
              type="submit"
              disabled={savingPassword}
              className="btn-primary-glow px-5 py-2.5 rounded-xl text-sm font-semibold text-white disabled:opacity-50"
            >
              {savingPassword ? "Updating..." : "Update Password"}
            </button>
          </form>
        </div>
      </div>
    </WorkspaceShell>
  );
}
