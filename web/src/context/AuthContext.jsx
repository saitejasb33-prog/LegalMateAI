import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiFetch } from "../lib/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [preferences, setPreferences] = useState({
    theme: "light",
    animations_enabled: true,
    reduced_motion: false,
    default_provider_mode: "automatic",
    preferred_language: "Auto-detect",
  });
  const [meta, setMeta] = useState({
    disclaimer:
      "LegalMateAI provides general legal information and awareness for educational purposes. It does not provide professional legal advice or replace a qualified lawyer.",
    categories: {},
    supported_gemini_models: ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash"],
  });
  const [loading, setLoading] = useState(true);

  const applyThemeAndMotion = useCallback((prefs) => {
    const root = document.documentElement;
    if (prefs?.theme === "dark") {
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
    }
    if (prefs?.reduced_motion || prefs?.animations_enabled === false) {
      root.classList.add("no-motion");
    } else {
      root.classList.remove("no-motion");
    }
  }, []);

  const refreshSession = useCallback(async () => {
    try {
      const [metaRes, meRes] = await Promise.allSettled([
        apiFetch("/api/meta"),
        apiFetch("/api/auth/session"),
      ]);
      if (metaRes.status === "fulfilled") {
        setMeta(metaRes.value);
      }
      if (meRes.status === "fulfilled" && meRes.value?.authenticated && meRes.value?.user) {
        setUser(meRes.value.user);
        setPreferences(meRes.value.preferences);
        applyThemeAndMotion(meRes.value.preferences);
      } else {
        setUser(null);
        applyThemeAndMotion({ theme: "light", animations_enabled: true, reduced_motion: false });
      }
    } finally {
      setLoading(false);
    }
  }, [applyThemeAndMotion]);

  useEffect(() => {
    refreshSession();
  }, [refreshSession]);

  const login = async (email, password, rememberMe = false) => {
    const data = await apiFetch("/api/auth/login", {
      method: "POST",
      body: { email, password, remember_me: rememberMe },
    });
    setUser(data.user);
    setPreferences(data.preferences);
    applyThemeAndMotion(data.preferences);
    return data;
  };

  const register = async (fullName, email, password, confirmPassword) => {
    const data = await apiFetch("/api/auth/register", {
      method: "POST",
      body: {
        full_name: fullName,
        email,
        password,
        confirm_password: confirmPassword,
      },
    });
    setUser(data.user);
    setPreferences(data.preferences);
    applyThemeAndMotion(data.preferences);
    return data;
  };

  const logout = async () => {
    await apiFetch("/api/auth/logout", { method: "POST" });
    setUser(null);
    applyThemeAndMotion({ theme: "light", animations_enabled: true, reduced_motion: false });
  };

  const updatePreferences = async (patch) => {
    const next = { ...preferences, ...patch };
    setPreferences(next);
    applyThemeAndMotion(next);
    if (user) {
      const res = await apiFetch("/api/settings", {
        method: "PUT",
        body: patch,
      });
      setPreferences(res.preferences);
      applyThemeAndMotion(res.preferences);
      return res;
    }
    return { preferences: next };
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        setUser,
        preferences,
        setPreferences,
        meta,
        loading,
        login,
        register,
        logout,
        refreshSession,
        updatePreferences,
        applyThemeAndMotion,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
