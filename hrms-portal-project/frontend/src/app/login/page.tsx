"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { Button, Input } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { ApiRequestError } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const { login, isAuthenticated, isLoading: authLoading } = useAuth();

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isLocked, setIsLocked] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<{
    username?: string;
    password?: string;
  }>({});

  // Redirect if already authenticated
  useEffect(() => {
    if (!authLoading && isAuthenticated) {
      router.replace("/");
    }
  }, [isAuthenticated, authLoading, router]);

  /**
   * Client-side validation before making the API call.
   * Returns true if valid, false otherwise.
   */
  function validateFields(): boolean {
    const errors: { username?: string; password?: string } = {};

    if (!username.trim()) {
      errors.username = "Username is required";
    } else if (username.length > 254) {
      errors.username = "Username must be at most 254 characters";
    }

    if (!password) {
      errors.password = "Password is required";
    } else if (password.length < 8) {
      errors.password = "Password must be at least 8 characters";
    } else if (password.length > 128) {
      errors.password = "Password must be at most 128 characters";
    }

    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setIsLocked(false);

    if (!validateFields()) {
      return;
    }

    setIsSubmitting(true);

    try {
      await login({ username: username.trim(), password });
      router.replace("/");
    } catch (err) {
      if (err instanceof ApiRequestError) {
        if (err.status === 423) {
          // Account locked
          setIsLocked(true);
          setError(
            "Your account has been temporarily locked due to too many failed login attempts. Please try again in 15 minutes."
          );
        } else if (err.status === 401) {
          // Invalid credentials - opaque message (Req 1.2)
          setError("Invalid credentials. Please check your username and password.");
        } else if (err.status === 422) {
          // Validation error from server
          setError("Please check your input and try again.");
          if (err.errors) {
            const newFieldErrors: { username?: string; password?: string } = {};
            for (const fieldError of err.errors) {
              if (fieldError.field === "username") {
                newFieldErrors.username = fieldError.message;
              } else if (fieldError.field === "password") {
                newFieldErrors.password = fieldError.message;
              }
            }
            setFieldErrors(newFieldErrors);
          }
        } else {
          setError("An unexpected error occurred. Please try again later.");
        }
      } else {
        setError("Unable to connect to the server. Please check your connection.");
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  // Show nothing while checking auth state to prevent flash
  if (authLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="animate-pulse text-gray-600" role="status" aria-live="polite">Loading...</div>
      </div>
    );
  }

  // Don't render login form if already authenticated (redirect in progress)
  if (isAuthenticated) {
    return null;
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50 px-4">
      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <h1 className="text-3xl font-bold text-gray-900">Timesheet AI</h1>
          <p className="mt-2 text-sm text-gray-600">
            Sign in to manage your timesheets
          </p>
        </div>

        <form
          onSubmit={handleSubmit}
          className="bg-white rounded-lg shadow-sm border border-gray-200 p-8 space-y-6"
          noValidate
        >
          {error && (
            <div
              className={`px-4 py-3 rounded-md text-sm ${
                isLocked
                  ? "bg-amber-50 border border-amber-200 text-amber-800"
                  : "bg-red-50 border border-red-200 text-red-700"
              }`}
              role="alert"
              aria-live="assertive"
            >
              {isLocked && (
                <span className="font-medium block mb-1">Account Locked</span>
              )}
              {error}
            </div>
          )}

          <Input
            label="Username"
            type="text"
            value={username}
            onChange={(e) => {
              setUsername(e.target.value);
              if (fieldErrors.username) {
                setFieldErrors((prev) => ({ ...prev, username: undefined }));
              }
            }}
            placeholder="Enter your username"
            required
            autoComplete="username"
            maxLength={254}
            error={fieldErrors.username}
            disabled={isSubmitting}
            aria-required="true"
          />

          <Input
            label="Password"
            type="password"
            value={password}
            onChange={(e) => {
              setPassword(e.target.value);
              if (fieldErrors.password) {
                setFieldErrors((prev) => ({ ...prev, password: undefined }));
              }
            }}
            placeholder="Enter your password"
            required
            autoComplete="current-password"
            maxLength={128}
            error={fieldErrors.password}
            disabled={isSubmitting}
            aria-required="true"
          />

          <Button
            type="submit"
            className="w-full"
            disabled={isSubmitting}
            size="lg"
          >
            {isSubmitting ? "Signing in..." : "Sign In"}
          </Button>
        </form>
      </div>
    </div>
  );
}
