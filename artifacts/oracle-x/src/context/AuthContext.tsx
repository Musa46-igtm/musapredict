import React, { createContext, useContext, useMemo, useState, useCallback } from "react";

export interface AuthUser {
  id: string;
  email: string | null;
  firstName: string | null;
  profileImageUrl: string | null;
}

interface AuthState {
  user: AuthUser | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  signIn: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, firstName?: string) => Promise<void>;
  logout: () => Promise<void>;
  error: string | null;
  clearError: () => void;
}

const AuthContext = createContext<AuthState | null>(null);
const anonymousUser: AuthUser = {
  id: "anonymous",
  email: null,
  firstName: "Guest",
  profileImageUrl: null,
};

/** Musa Predict is public: predictions and AI questions do not require an account. */
export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user] = useState<AuthUser>(anonymousUser);
  const [error, setError] = useState<string | null>(null);
  const clearError = useCallback(() => setError(null), []);
  const unavailableAuth = useCallback(async () => {
    setError("Accounts are not required for Musa Predict.");
  }, []);
  const logout = useCallback(async () => {
    setError(null);
  }, []);

  const value = useMemo<AuthState>(() => ({
    user,
    isLoading: false,
    isAuthenticated: true,
    signIn: unavailableAuth,
    register: unavailableAuth,
    logout,
    error,
    clearError,
  }), [clearError, error, logout, unavailableAuth, user]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
