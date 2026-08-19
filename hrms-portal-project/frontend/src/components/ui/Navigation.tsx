"use client";

import { useState, useCallback } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/lib/auth";

const navLinks = [
  { href: "/", label: "Dashboard", icon: "📊" },
  { href: "/timesheets", label: "Timesheets", icon: "📝" },
  { href: "/performance", label: "My Performance", icon: "📈" },
  { href: "/admin", label: "Admin", icon: "⚙️" },
];

export function Navigation() {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const toggleMobileMenu = useCallback(() => {
    setMobileMenuOpen((prev) => !prev);
  }, []);

  const closeMobileMenu = useCallback(() => {
    setMobileMenuOpen(false);
  }, []);

  return (
    <nav
      className="bg-navy-900 border-b border-navy-800 shadow-lg sticky top-0 z-50"
      aria-label="Main navigation"
    >
      <div className="max-w-[2560px] mx-auto px-3 sm:px-4 md:px-6 lg:px-8">
        <div className="flex items-center justify-between h-14 sm:h-16">
          {/* Logo / Brand */}
          <div className="flex items-center gap-2 min-w-0 shrink-0">
            <Link
              href="/"
              className="text-lg sm:text-xl font-bold text-white whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-400 focus-visible:ring-offset-2 focus-visible:ring-offset-navy-900 rounded"
              aria-label="Timesheet AI - Go to Dashboard"
            >
              Timesheet AI
            </Link>
          </div>

          {/* Desktop navigation links (768px and above) */}
          <div
            className="hidden md:flex items-center space-x-1"
            role="menubar"
            aria-label="Main menu"
          >
            {navLinks.map((link) => {
              const isActive = pathname === link.href;
              return (
                <Link
                  key={link.href}
                  href={link.href}
                  role="menuitem"
                  className={`
                    flex items-center gap-1.5 px-4 py-2 rounded-full text-sm font-medium transition-all
                    focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-400 focus-visible:ring-offset-2 focus-visible:ring-offset-navy-900
                    ${
                      isActive
                        ? "bg-primary-600 text-white shadow-md"
                        : "text-gray-300 hover:bg-navy-800 hover:text-white"
                    }
                  `}
                  aria-current={isActive ? "page" : undefined}
                >
                  <span aria-hidden="true">{link.icon}</span>
                  {link.label}
                </Link>
              );
            })}
          </div>

          {/* User info and actions */}
          <div className="flex items-center gap-2 sm:gap-4 shrink-0">
            {user && (
              <span className="hidden lg:inline text-sm text-gray-300 truncate max-w-[180px]">
                {user.name}
              </span>
            )}
            <button
              onClick={logout}
              className="hidden sm:inline-flex items-center gap-1.5 px-3 py-2 rounded-md text-sm font-medium text-gray-300 hover:bg-navy-800 hover:text-white transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-400 focus-visible:ring-offset-2 focus-visible:ring-offset-navy-900"
              aria-label="Sign out"
              type="button"
            >
              <span aria-hidden="true">🚪</span>
              <span className="hidden md:inline">Sign Out</span>
            </button>

            {/* Mobile menu toggle button (below 768px) */}
            <button
              onClick={toggleMobileMenu}
              className="md:hidden inline-flex items-center justify-center p-2 rounded-md text-gray-300 hover:bg-navy-800 hover:text-white transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-400 focus-visible:ring-offset-2 focus-visible:ring-offset-navy-900"
              aria-expanded={mobileMenuOpen}
              aria-controls="mobile-navigation"
              aria-label={mobileMenuOpen ? "Close navigation menu" : "Open navigation menu"}
              type="button"
            >
              {mobileMenuOpen ? (
                <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" strokeWidth="2" stroke="currentColor" aria-hidden="true">
                  <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
                </svg>
              ) : (
                <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" strokeWidth="2" stroke="currentColor" aria-hidden="true">
                  <path strokeLinecap="round" strokeLinejoin="round" d="M3.75 6.75h16.5M3.75 12h16.5m-16.5 5.25h16.5" />
                </svg>
              )}
            </button>
          </div>
        </div>

        {/* Mobile navigation panel (below 768px) */}
        <div
          id="mobile-navigation"
          className={`md:hidden transition-all duration-200 ease-in-out overflow-hidden ${
            mobileMenuOpen ? "max-h-96 opacity-100 pb-3" : "max-h-0 opacity-0"
          }`}
          role="menu"
          aria-label="Mobile navigation menu"
        >
          <div className="flex flex-col space-y-1 border-t border-navy-700 pt-2">
            {navLinks.map((link) => {
              const isActive = pathname === link.href;
              return (
                <Link
                  key={link.href}
                  href={link.href}
                  role="menuitem"
                  onClick={closeMobileMenu}
                  className={`
                    flex items-center gap-2 px-3 py-2.5 rounded-md text-sm font-medium transition-colors
                    focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-400 focus-visible:ring-offset-2 focus-visible:ring-offset-navy-900
                    ${
                      isActive
                        ? "bg-primary-600 text-white"
                        : "text-gray-300 hover:bg-navy-800 hover:text-white"
                    }
                  `}
                  aria-current={isActive ? "page" : undefined}
                >
                  <span aria-hidden="true">{link.icon}</span>
                  {link.label}
                </Link>
              );
            })}

            {/* Mobile sign out */}
            <button
              onClick={() => {
                closeMobileMenu();
                logout();
              }}
              className="flex items-center gap-2 px-3 py-2.5 rounded-md text-sm font-medium text-gray-300 hover:bg-navy-800 hover:text-white transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-400 focus-visible:ring-offset-2 focus-visible:ring-offset-navy-900 w-full text-left"
              aria-label="Sign out"
              type="button"
              role="menuitem"
            >
              <span aria-hidden="true">🚪</span>
              Sign Out
            </button>
          </div>
        </div>
      </div>
    </nav>
  );
}
