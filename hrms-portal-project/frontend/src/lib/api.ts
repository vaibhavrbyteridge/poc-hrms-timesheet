import type { ApiError } from "./types";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "/api";

/**
 * Custom error class for API responses.
 */
export class ApiRequestError extends Error {
  status: number;
  correlationId?: string;
  errors?: ApiError["errors"];

  constructor(message: string, status: number, correlationId?: string, errors?: ApiError["errors"]) {
    super(message);
    this.name = "ApiRequestError";
    this.status = status;
    this.correlationId = correlationId;
    this.errors = errors;
  }
}

/**
 * Retrieves the stored JWT token.
 */
function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("access_token");
}

/**
 * Stores the JWT token.
 */
export function setToken(token: string): void {
  if (typeof window === "undefined") return;
  localStorage.setItem("access_token", token);
}

/**
 * Removes the stored JWT token.
 */
export function removeToken(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem("access_token");
}

/**
 * Checks if a token exists (client-side only).
 */
export function hasToken(): boolean {
  return getToken() !== null;
}

/**
 * Core fetch wrapper with JWT handling, error parsing, and token expiry detection.
 */
export async function apiFetch<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();

  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string>),
  };

  // Only set Content-Type for requests with a body
  if (options.method && options.method !== "GET" && options.method !== "HEAD") {
    headers["Content-Type"] = "application/json";
  }

  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...options,
    headers,
  });

  // Handle token expiry — throw error, let auth context handle it
  if (response.status === 401) {
    throw new ApiRequestError("Authentication required", 401);
  }

  if (!response.ok) {
    let errorBody: ApiError | null = null;
    try {
      errorBody = await response.json();
    } catch {
      // Response body may not be JSON
    }

    throw new ApiRequestError(
      errorBody?.detail || `Request failed with status ${response.status}`,
      response.status,
      errorBody?.correlation_id,
      errorBody?.errors
    );
  }

  // Handle 204 No Content
  if (response.status === 204) {
    return undefined as unknown as T;
  }

  return response.json() as Promise<T>;
}

/**
 * Convenience methods for common HTTP verbs.
 */
export const api = {
  get<T>(endpoint: string): Promise<T> {
    return apiFetch<T>(endpoint, { method: "GET" });
  },

  post<T>(endpoint: string, body?: unknown): Promise<T> {
    return apiFetch<T>(endpoint, {
      method: "POST",
      body: body ? JSON.stringify(body) : undefined,
    });
  },

  put<T>(endpoint: string, body?: unknown): Promise<T> {
    return apiFetch<T>(endpoint, {
      method: "PUT",
      body: body ? JSON.stringify(body) : undefined,
    });
  },

  delete<T>(endpoint: string): Promise<T> {
    return apiFetch<T>(endpoint, { method: "DELETE" });
  },
};
