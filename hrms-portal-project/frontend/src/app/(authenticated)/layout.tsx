"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Navigation } from "@/components/ui/Navigation";
import { useAuth } from "@/lib/auth";

export default function AuthenticatedLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const router = useRouter();
  const { isAuthenticated, isLoading } = useAuth();

  // Redirect unauthenticated users to login within 1 second (Req 17.5)
  useEffect(() => {
    if (!isLoading && !isAuthenticated) {
      const timer = setTimeout(() => {
        router.replace("/login");
      }, 0);
      return () => clearTimeout(timer);
    }
  }, [isAuthenticated, isLoading, router]);

  // Show loading state while checking authentication
  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="animate-pulse text-gray-600" role="status" aria-live="polite">
          Loading...
        </div>
      </div>
    );
  }

  // Don't render protected content if not authenticated
  if (!isAuthenticated) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="animate-pulse text-gray-600" role="status" aria-live="polite">
          Redirecting...
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col responsive-container">
      {/* Skip navigation link for keyboard users (WCAG 2.1 AA - 2.4.1) */}
      <a href="#main-content" className="skip-nav">
        Skip to main content
      </a>

      {/* Persistent navigation visible on all authenticated pages (Req 17.1) */}
      <Navigation />

      {/* Main content area with responsive padding
          - Single-column below 768px (stacks naturally via child grids)
          - Multi-column at/above 768px (via md: prefixed grids in pages)
          - Usable from 320px to 2560px viewport widths */}
      <main
        id="main-content"
        className="flex-1 w-full max-w-[2560px] mx-auto px-3 sm:px-4 md:px-6 lg:px-8 py-4 sm:py-6"
        role="main"
        aria-label="Page content"
        tabIndex={-1}
      >
        {children}
      </main>
    </div>
  );
}
