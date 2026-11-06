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
  signUp: (payload: SignUpPayload) => Promise<User>;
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
      set({ user, isInitialized: true });
    } catch {
      set({ user: null, isInitialized: true });
    } finally {
      set({ isLoading: false });
    }
  },

  signIn: async (payload) => {
    set({ isLoading: true });
    try {
      const res = await authApi.signIn(payload);
      set({ user: res.user, isInitialized: true });
      return res.user;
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
      await authApi.signOut();
      set({ user: null });
    } finally {
      set({ isLoading: false });
    }
  },

  setUser: (user) => set({ user }),
}));

