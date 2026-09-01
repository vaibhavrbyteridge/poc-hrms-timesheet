"use client";

import { usePathname } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { useTheme } from "@/lib/theme";

const titleMap: Record<string, string> = {
  "/": "Dashboard",
  "/chat": "AI Assistant",
  "/timesheets": "Timesheets",
  "/performance": "My Performance",
  "/connections": "Data Sources",
  "/admin": "Admin",
};

/**
 * Top header bar that sits above the page content, to the right of the sidebar.
 *
 * Shows the current section title, a light/dark theme toggle, the signed-in
 * user, and a sign-out action. On mobile it also renders the sidebar toggle.
 * Presentational only.
 */
export function Topbar({ onOpenMobileNav }: { onOpenMobileNav: () => void }) {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();

  const title = titleMap[pathname] ?? "Timesheet AI";
  const isDark = theme === "dark";

  return (
    <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-gray-200 bg-white px-3 dark:border-navy-800 dark:bg-navy-900 sm:px-6">
      {/* Mobile: open sidebar */}
      <button
        onClick={onOpenMobileNav}
        className="md:hidden inline-flex h-9 w-9 items-center justify-center rounded-md text-gray-600 hover:bg-gray-100 hover:text-gray-900 dark:text-gray-300 dark:hover:bg-navy-800 dark:hover:text-white transition-colors"
        aria-label="Open navigation menu"
        type="button"
      >
        <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" strokeWidth="2" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" d="M3.75 6.75h16.5M3.75 12h16.5m-16.5 5.25h16.5" />
        </svg>
      </button>

      {/* Section title */}
      <div className="min-w-0">
        <span className="text-base font-semibold text-gray-900 dark:text-white truncate">
          {title}
        </span>
      </div>

      {/* Right cluster */}
      <div className="ml-auto flex items-center gap-2 sm:gap-3">
        {/* Theme toggle (replaces the old LIVE pill) */}
        <button
          onClick={toggleTheme}
          className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-gray-300 text-gray-600 hover:bg-gray-100 hover:text-gray-900 dark:border-navy-700 dark:text-gray-300 dark:hover:bg-navy-800 dark:hover:text-white transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-400"
          aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}
          title={isDark ? "Switch to light mode" : "Switch to dark mode"}
          type="button"
        >
          {isDark ? (
            // Sun icon → click to go light
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="h-5 w-5">
              <circle cx="12" cy="12" r="4" />
              <path
                strokeLinecap="round"
                d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"
              />
            </svg>
          ) : (
            // Moon icon → click to go dark
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="h-5 w-5">
              <path d="M21 12.79A9 9 0 1111.21 3 7 7 0 0021 12.79z" strokeLinejoin="round" />
            </svg>
          )}
        </button>

        {/* User chip */}
        {user && (
          <div className="hidden sm:flex items-center gap-2 rounded-full bg-gray-100 px-2.5 py-1 dark:bg-navy-800">
            <span className="flex h-6 w-6 items-center justify-center rounded-full bg-primary-600 text-xs font-bold text-white">
              {(user.name || "U").charAt(0).toUpperCase()}
            </span>
            <span className="text-sm text-gray-700 dark:text-gray-200 max-w-[140px] truncate">
              {user.name}
            </span>
          </div>
        )}

        <button
          onClick={logout}
          className="inline-flex items-center rounded-md px-3 py-1.5 text-sm font-medium text-gray-600 hover:bg-gray-100 hover:text-gray-900 dark:text-gray-300 dark:hover:bg-navy-800 dark:hover:text-white transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-400"
          aria-label="Sign out"
          type="button"
        >
          Sign Out
        </button>
      </div>
    </header>
  );
}
