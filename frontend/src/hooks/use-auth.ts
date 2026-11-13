"use client";

import { create } from "zustand";
import { User } from "@/lib/api/types";
import { authApi, setClientSessionToken, SignInPayload, SignUpPayload } from "@/lib/api/auth";

interface AuthState {
  user: User | null;
  isLoading: boolean;
  isInitialized: boolean;
  checkAuth: () => Promise<void>;
  signInWithGoogle: (credential: string) => Promise<User>;
  signInWithDevMock: (email?: string, name?: string) => Promise<User>;
  signOut: () => Promise<void>;
  setUser: (user: User | null) => void;
}

export const useAuth = create<AuthState>((set) => ({
  user: null,
  isLoading: false,
  isInitialized: false,

  checkAuth: async () => {
    set({ isLoading: true });
    try {
      const user = await authApi.getMe();
      if (typeof window !== "undefined") {
        const token = localStorage.getItem("julius_token");
        if (token) {
          setClientSessionToken(token);
        }
      }
      set({ user, isInitialized: true });
    } catch {
      // Real unauthenticated state - no mock guest fallback
      set({ user: null, isInitialized: true });
    } finally {
      set({ isLoading: false });
    }
  },

  signInWithGoogle: async (credential: string) => {
    set({ isLoading: true });
    try {
      const res = await authApi.googleSignIn(credential);
      set({ user: res.user, isInitialized: true });
      return res.user;
    } finally {
      set({ isLoading: false });
    }
  },

  signInWithDevMock: async (email = "developer@julius.ai", name = "Julius Developer") => {
    set({ isLoading: true });
    try {
      const res = await authApi.devMockSignIn(email, name);
      set({ user: res.user, isInitialized: true });
      return res.user;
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
