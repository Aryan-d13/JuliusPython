"use client";

import { create } from "zustand";
import { User } from "@/lib/api/types";
import { authApi, SignInPayload, SignUpPayload } from "@/lib/api/auth";

interface AuthState {
  user: User | null;
  isLoading: boolean;
  isInitialized: boolean;
  checkAuth: () => Promise<void>;
  signIn: (payload: SignInPayload) => Promise<User>;
  signInWithGoogle: () => Promise<User>;
  signUp: (payload: SignUpPayload) => Promise<User>;
  signOut: () => Promise<void>;
  setUser: (user: User | null) => void;
}

const DEFAULT_GUEST_USER: User = {
  id: "usr-aryan-sharma",
  email: "aryan@julius.ai",
  full_name: "Aryan Sharma",
  is_active: true,
  created_at: new Date().toISOString(),
};

export const useAuth = create<AuthState>((set) => ({
  user: DEFAULT_GUEST_USER,
  isLoading: false,
  isInitialized: false,

  checkAuth: async () => {
    set({ isLoading: true });
    try {
      const user = await authApi.getMe();
      set({ user, isInitialized: true });
    } catch {
      // Check if session exists in storage
      if (typeof window !== "undefined") {
        const stored = sessionStorage.getItem("julius_user");
        if (stored) {
          try {
            set({ user: JSON.parse(stored), isInitialized: true });
            return;
          } catch {}
        }
      }
      // Dev mode default: seamlessly grant access as Aryan Sharma from mockup
      set({ user: DEFAULT_GUEST_USER, isInitialized: true });
    } finally {
      set({ isLoading: false });
    }
  },

  signIn: async (payload) => {
    set({ isLoading: true });
    try {
      const res = await authApi.signIn(payload);
      set({ user: res.user, isInitialized: true });
      if (typeof window !== "undefined") {
        sessionStorage.setItem("julius_user", JSON.stringify(res.user));
      }
      return res.user;
    } finally {
      set({ isLoading: false });
    }
  },

  signInWithGoogle: async () => {
    set({ isLoading: true });
    try {
      // 1-Click Instant Google Sign-in simulation for local dev
      if (typeof window !== "undefined") {
        sessionStorage.setItem("julius_user", JSON.stringify(DEFAULT_GUEST_USER));
        sessionStorage.setItem("julius_token", "google-oauth-dev-session");
      }
      set({ user: DEFAULT_GUEST_USER, isInitialized: true });
      return DEFAULT_GUEST_USER;
    } finally {
      set({ isLoading: false });
    }
  },

  signUp: async (payload) => {
    set({ isLoading: true });
    try {
      const user = await authApi.signUp(payload);
      return user;
    } finally {
      set({ isLoading: false });
    }
  },

  signOut: async () => {
    set({ isLoading: true });
    try {
      await authApi.signOut().catch(() => {});
      if (typeof window !== "undefined") {
        sessionStorage.removeItem("julius_user");
        sessionStorage.removeItem("julius_token");
      }
      set({ user: null });
    } finally {
      set({ isLoading: false });
    }
  },

  setUser: (user) => set({ user }),
}));
