"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Masthead } from "@/components/shell/Masthead";
import { PrimaryNav } from "@/components/shell/PrimaryNav";
import { useAuth } from "@/lib/auth";

export default function AuthenticatedLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const router = useRouter();
  const { isAuthenticated, isLoading } = useAuth();

  useEffect(() => {
    if (!isLoading && !isAuthenticated) {
      const timer = setTimeout(() => {
        router.replace("/login");
      }, 0);
      return () => clearTimeout(timer);
    }
  }, [isAuthenticated, isLoading, router]);

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center" style={{ background: "var(--page-bg)" }}>
        <div className="animate-pulse text-[var(--text-secondary)]" role="status" aria-live="polite">
          Loading...
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return (
      <div className="min-h-screen flex items-center justify-center" style={{ background: "var(--page-bg)" }}>
        <div className="animate-pulse text-[var(--text-secondary)]" role="status" aria-live="polite">
          Redirecting...
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen" style={{ background: "var(--page-bg)" }}>
      <a href="#main-content" className="skip-nav">
        Skip to main content
      </a>

      {/* Navy masthead + white horizontal nav (sticky) */}
      <div className="sticky top-0 z-40">
        <Masthead />
        <PrimaryNav />
      </div>

      {/* Centered 1280px content frame with 24px gutters */}
      <main
        id="main-content"
        className="mx-auto max-w-[1280px] px-4 sm:px-6 py-6"
        role="main"
        aria-label="Page content"
        tabIndex={-1}
      >
        {children}
      </main>
    </div>
  );
}
