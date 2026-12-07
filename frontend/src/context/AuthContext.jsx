import React, { createContext, useContext, useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api, LOCAL_TOKEN_KEY, LOCAL_USER_KEY } from "../lib/api";
import { isSupabaseConfigured, supabase } from "../lib/supabase";

const AuthContext = createContext(null);

function normalizeLocalUser(u) {
  if (!u) return null;
  return {
    ...u,
    user_metadata: { full_name: u.full_name || "" },
  };
}

export function AuthProvider({ children }) {
  const queryClient = useQueryClient();
  const [session, setSession] = useState(null);
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const authMode = isSupabaseConfigured ? "supabase" : "local";

  useEffect(() => {
    if (isSupabaseConfigured && supabase) {
      supabase.auth.getSession().then(({ data }) => {
        setSession(data?.session || null);
        setUser(data?.session?.user || null);
        setLoading(false);
      });

      const { data: listener } = supabase.auth.onAuthStateChange((_event, nextSession) => {
        setSession(nextSession || null);
        setUser(nextSession?.user || null);
        setLoading(false);
      });

      return () => {
        listener?.subscription?.unsubscribe();
      };
    }

    // Local SQLite + FastAPI JWT auth mode
    const token = localStorage.getItem(LOCAL_TOKEN_KEY);
    if (!token) {
      setLoading(false);
      return undefined;
    }

    api.auth
      .me()
      .then((me) => {
        const normalized = normalizeLocalUser(me);
        localStorage.setItem(LOCAL_USER_KEY, JSON.stringify(normalized));
        setSession({ access_token: token, user: normalized });
        setUser(normalized);
      })
      .catch((err) => {
        if (err?.status === 401) {
          localStorage.removeItem(LOCAL_TOKEN_KEY);
          localStorage.removeItem(LOCAL_USER_KEY);
          setSession(null);
          setUser(null);
        } else {
          // Backend temporarily unreachable; fall back to cached user so user gets connection banner instead of forced logout
          try {
            const cached = JSON.parse(localStorage.getItem(LOCAL_USER_KEY) || "null");
            if (cached) {
              setSession({ access_token: token, user: cached });
              setUser(cached);
            }
          } catch {
            // ignore corrupt storage
          }
        }
      })
      .finally(() => {
        setLoading(false);
      });

    return undefined;
  }, []);

  const signIn = async (email, password) => {
    if (isSupabaseConfigured && supabase) {
      const { data, error } = await supabase.auth.signInWithPassword({ email, password });
      if (error) throw error;
      return data;
    }

    const res = await api.auth.signIn({ email, password });
    const normalized = normalizeLocalUser(res.user);
    localStorage.setItem(LOCAL_TOKEN_KEY, res.access_token);
    localStorage.setItem(LOCAL_USER_KEY, JSON.stringify(normalized));
    const nextSession = { access_token: res.access_token, user: normalized };
    setSession(nextSession);
    setUser(normalized);
    queryClient.clear();
    return nextSession;
  };

  const signUp = async (email, password, fullName) => {
    if (isSupabaseConfigured && supabase) {
      const { data, error } = await supabase.auth.signUp({
        email,
        password,
        options: { data: { full_name: fullName } },
      });
      if (error) throw error;
      return data;
    }

    const res = await api.auth.signUp({ email, password, fullName });
    const normalized = normalizeLocalUser(res.user);
    localStorage.setItem(LOCAL_TOKEN_KEY, res.access_token);
    localStorage.setItem(LOCAL_USER_KEY, JSON.stringify(normalized));
    const nextSession = { access_token: res.access_token, user: normalized };
    setSession(nextSession);
    setUser(normalized);
    queryClient.clear();
    return { session: nextSession, user: normalized };
  };

  const signOut = async () => {
    if (isSupabaseConfigured && supabase) {
      await supabase.auth.signOut();
    } else {
      localStorage.removeItem(LOCAL_TOKEN_KEY);
      localStorage.removeItem(LOCAL_USER_KEY);
      setSession(null);
      setUser(null);
    }
    queryClient.clear();
  };

  return (
    <AuthContext.Provider
      value={{ session, user, loading, signIn, signUp, signOut, isSupabaseConfigured, authMode }}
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
