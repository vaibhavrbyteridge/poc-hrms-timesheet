"use client";

import {
  createContext,
  useContext,
  useState,
  useEffect,
  useCallback,
  useRef,
  type ReactNode,
} from "react";
import { api, setToken, removeToken, hasToken } from "./api";
import type { LoginRequest, LoginResponse, UserProfile } from "./types";
import React from "react";

/** Session duration in milliseconds (60 minutes) */
const SESSION_DURATION_MS = 60 * 60 * 1000;

/** Token expiry key in localStorage */
const TOKEN_EXPIRY_KEY = "token_expiry";

interface AuthContextValue {
  user: UserProfile | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (credentials: LoginRequest) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

/**
 * Stores the token expiry timestamp in localStorage.
 */
function setTokenExpiry(expiresIn: number): void {
  if (typeof window === "undefined") return;
  const expiryTime = Date.now() + expiresIn * 1000;
  localStorage.setItem(TOKEN_EXPIRY_KEY, expiryTime.toString());
}

/**
 * Checks if the stored token has expired based on the local expiry timestamp.
 */
function isTokenExpired(): boolean {
  if (typeof window === "undefined") return true;
  const expiry = localStorage.getItem(TOKEN_EXPIRY_KEY);
  if (!expiry) return true;
  return Date.now() >= parseInt(expiry, 10);
}

/**
 * Removes the token expiry from localStorage.
 */
function clearTokenExpiry(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem(TOKEN_EXPIRY_KEY);
}

/**
 * AuthProvider wraps the application and provides authentication state and methods.
 */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const expiryTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const isAuthenticated = user !== null;

  /**
   * Clears auth state and redirects to login.
   */
  const clearAuthAndRedirect = useCallback(() => {
    removeToken();
    clearTokenExpiry();
    setUser(null);
    if (expiryTimerRef.current) {
      clearTimeout(expiryTimerRef.current);
      expiryTimerRef.current = null;
    }
    if (typeof window !== "undefined" && window.location.pathname !== "/login") {
      window.location.href = "/login";
    }
  }, []);

  /**
   * Schedules a session expiry check. When the token expires, the user is
   * redirected to login for re-authentication.
   */
  const scheduleSessionExpiry = useCallback(
    (expiresInMs: number) => {
      if (expiryTimerRef.current) {
        clearTimeout(expiryTimerRef.current);
      }
      // Ensure minimum of 1 second to avoid immediate firing
      const delay = Math.max(expiresInMs, 1000);
      expiryTimerRef.current = setTimeout(() => {
        clearAuthAndRedirect();
      }, delay);
    },
    [clearAuthAndRedirect]
  );

  /**
   * Fetches the current user profile using the stored token.
   */
  const fetchUser = useCallback(async (): Promise<UserProfile | null> => {
    try {
      const profile = await api.get<UserProfile>("/auth/me");
      return profile;
    } catch {
      return null;
    }
  }, []);

  /**
   * Initialize auth state on mount: check for existing token and validate.
   */
  useEffect(() => {
    async function initAuth() {
      if (!hasToken() || isTokenExpired()) {
        removeToken();
        clearTokenExpiry();
        setIsLoading(false);
        return;
      }

      const profile = await fetchUser();
      if (profile) {
        setUser(profile);
        // Schedule expiry based on remaining time
        const expiry = localStorage.getItem(TOKEN_EXPIRY_KEY);
        if (expiry) {
          const remaining = parseInt(expiry, 10) - Date.now();
          if (remaining > 0) {
            scheduleSessionExpiry(remaining);
          }
        }
      }
      // Don't clear token on fetchUser failure — might be temporary network issue
      setIsLoading(false);
    }

    initAuth();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  /**
   * Cleanup expiry timer on unmount.
   */
  useEffect(() => {
    return () => {
      if (expiryTimerRef.current) {
        clearTimeout(expiryTimerRef.current);
      }
    };
  }, []);

  /**
   * Login with username and password.
   * Stores the token, sets expiry, and fetches the user profile.
   */
  const login = useCallback(
    async (credentials: LoginRequest): Promise<void> => {
      const response = await api.post<LoginResponse>("/auth/login", credentials);
      setToken(response.access_token);
      setTokenExpiry(response.expires_in);

      // Schedule session expiry
      const expiresInMs = response.expires_in * 1000;
      scheduleSessionExpiry(expiresInMs);

      // Fetch user profile
      const profile = await fetchUser();
      if (profile) {
        setUser(profile);
      }
    },
    [fetchUser, scheduleSessionExpiry]
  );

  /**
   * Logout the current user.
   * Calls the logout endpoint and clears local state.
   */
  const logout = useCallback(async (): Promise<void> => {
    try {
      await api.post("/auth/logout");
    } catch {
      // Continue with local cleanup even if API call fails
    }
    removeToken();
    clearTokenExpiry();
    setUser(null);
    if (expiryTimerRef.current) {
      clearTimeout(expiryTimerRef.current);
      expiryTimerRef.current = null;
    }
    if (typeof window !== "undefined") {
      window.location.href = "/login";
    }
  }, []);

  const value: AuthContextValue = {
    user,
    isAuthenticated,
    isLoading,
    login,
    logout,
  };

  return React.createElement(AuthContext.Provider, { value }, children);
}

/**
 * Hook to access auth context. Must be used within an AuthProvider.
 */
export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
