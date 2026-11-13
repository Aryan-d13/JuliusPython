import { apiClient } from "./client";
import { AuthResponse, User } from "./types";

export interface SignUpPayload {
  email: string;
  password: string;
  full_name?: string;
}

export interface SignInPayload {
  email: string;
  password: string;
}

export interface ResetPasswordPayload {
  token: string;
  new_password: string;
}

export interface UpdateProfilePayload {
  full_name?: string;
}

export interface UpdatePasswordPayload {
  current_password: string;
  new_password: string;
}

export function setClientSessionToken(token: string) {
  if (typeof window === "undefined" || !token) return;
  try {
    sessionStorage.setItem("julius_token", token);
    localStorage.setItem("julius_token", token);
    const isHttps = window.location.protocol === "https:";
    const secureFlag = isHttps ? "; Secure" : "";
    document.cookie = `julius_session=${token}; path=/; max-age=604800; SameSite=Lax${secureFlag}`;
  } catch (e) {
    console.error("Failed to store session token:", e);
  }
}

export function clearClientSessionToken() {
  if (typeof window === "undefined") return;
  try {
    sessionStorage.removeItem("julius_token");
    localStorage.removeItem("julius_token");
    document.cookie = "julius_session=; path=/; max-age=0";
    document.cookie = "julius_session=; path=/; max-age=0; Secure";
  } catch (e) {
    console.error("Failed to clear session token:", e);
  }
}

export const authApi = {
  async googleSignIn(credential: string): Promise<AuthResponse> {
    const res = await apiClient.post<AuthResponse>("/auth/google", { credential });
    if (res.data.token) {
      setClientSessionToken(res.data.token);
    }
    return res.data;
  },

  async devMockSignIn(email: string, full_name?: string): Promise<AuthResponse> {
    const res = await apiClient.post<AuthResponse>("/auth/dev-mock", { email, full_name });
    if (res.data.token) {
      setClientSessionToken(res.data.token);
    }
    return res.data;
  },

  async signUp(payload: SignUpPayload): Promise<User> {
    const res = await apiClient.post<User>("/auth/signup", payload);
    return res.data;
  },

  async signIn(payload: SignInPayload): Promise<AuthResponse> {
    const res = await apiClient.post<AuthResponse>("/auth/signin", payload);
    if (res.data.token) {
      setClientSessionToken(res.data.token);
    }
    return res.data;
  },

  async signOut(): Promise<void> {
    try {
      await apiClient.post("/auth/signout");
    } finally {
      clearClientSessionToken();
    }
  },

  async getMe(): Promise<User> {
    const res = await apiClient.get<User>("/auth/me");
    return res.data;
  },

  async forgotPassword(email: string): Promise<{ message: string }> {
    const res = await apiClient.post<{ message: string }>("/auth/forgot-password", {
      email,
    });
    return res.data;
  },

  async resetPassword(payload: ResetPasswordPayload): Promise<{ message: string }> {
    const res = await apiClient.post<{ message: string }>("/auth/reset-password", payload);
    return res.data;
  },

  async verifyEmail(token: string): Promise<User> {
    const res = await apiClient.post<User>("/auth/verify-email", { token });
    return res.data;
  },

  async updateProfile(payload: UpdateProfilePayload): Promise<User> {
    const res = await apiClient.put<User>("/auth/profile", payload);
    return res.data;
  },

  async updatePassword(payload: UpdatePasswordPayload): Promise<{ message: string }> {
    const res = await apiClient.put<{ message: string }>("/auth/password", payload);
    return res.data;
  },
};

