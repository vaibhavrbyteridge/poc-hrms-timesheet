"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useAuth } from "@/lib/auth";

/**
 * Navy masthead (56px): wordmark, center search, inbox, avatar + dropdown.
 * Settings and Sign Out live in the avatar dropdown (not the main nav).
 */
export function Masthead() {
  const { user, logout } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    function onClick(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    }
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  const initial = (user?.name || "U").charAt(0).toUpperCase();

  return (
    <header
      className="h-14 flex items-center gap-4 px-4 sm:px-6"
      style={{ background: "var(--navy-900)" }}
    >
      {/* Wordmark */}
      <Link
        href="/"
        className="flex items-center gap-2 shrink-0 font-bold text-[15px] tracking-tight"
        style={{ color: "var(--text-on-navy)" }}
        aria-label="Byteridge — Home"
      >
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src="/icons/byteridge_logo.png"
          alt="Byteridge"
          className="h-7 w-7 rounded-md object-contain bg-white p-0.5"
        />
        Byteridge
      </Link>

      {/* Center search */}
      <div className="flex-1 flex justify-center min-w-0">
        <div className="relative w-full max-w-[360px] hidden sm:block">
          <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-gray-400">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="h-4 w-4">
              <circle cx="11" cy="11" r="7" />
              <path d="M21 21l-4.3-4.3" strokeLinecap="round" />
            </svg>
          </span>
          <input
            type="text"
            aria-label="Search"
            placeholder="Search people, tasks, timesheets…"
            className="w-full rounded-full bg-white pl-9 pr-4 py-2 text-sm text-[var(--text-primary)] placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-white/40"
          />
        </div>
      </div>

      {/* Right cluster */}
      <div className="flex items-center gap-2 sm:gap-3 shrink-0">
        {/* Inbox */}
        <button
          type="button"
          aria-label="Inbox"
          className="relative flex h-9 w-9 items-center justify-center rounded-full hover:bg-white/10 transition-colors"
          style={{ color: "var(--text-on-navy)" }}
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="h-5 w-5">
            <path d="M3 8l7.9 5.3a2 2 0 002.2 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" strokeLinejoin="round" />
          </svg>
          <span className="absolute right-2 top-2 h-2 w-2 rounded-full" style={{ background: "var(--danger)" }} />
        </button>

        {/* Avatar + dropdown */}
        <div className="relative" ref={menuRef}>
          <button
            type="button"
            onClick={() => setMenuOpen((v) => !v)}
            aria-haspopup="menu"
            aria-expanded={menuOpen}
            className="flex items-center gap-2 rounded-full py-1 pl-1 pr-2 hover:bg-white/10 transition-colors"
          >
            <span
              className="flex h-8 w-8 items-center justify-center rounded-full text-sm font-semibold text-white"
              style={{ background: "var(--accent-500)" }}
            >
              {initial}
            </span>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="h-4 w-4 hidden sm:block" style={{ color: "var(--text-on-navy-muted)" }}>
              <path d="M6 9l6 6 6-6" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>

          {menuOpen && (
            <div
              role="menu"
              className="absolute right-0 mt-2 w-56 overflow-hidden rounded-xl bg-white shadow-lg ring-1 ring-black/5 z-50"
            >
              <div className="px-4 py-3 border-b border-[var(--border)]">
                <p className="text-sm font-semibold text-[var(--text-primary)] truncate">
                  {user?.name || "User"}
                </p>
                <p className="text-xs text-[var(--text-secondary)] truncate">
                  {user?.email || ""}
                </p>
              </div>
              <Link
                href="/admin"
                role="menuitem"
                onClick={() => setMenuOpen(false)}
                className="block px-4 py-2.5 text-sm text-[var(--text-primary)] hover:bg-[var(--accent-50)]"
              >
                Settings
              </Link>
              <button
                role="menuitem"
                onClick={() => {
                  setMenuOpen(false);
                  logout();
                }}
                className="block w-full text-left px-4 py-2.5 text-sm text-[var(--danger)] hover:bg-red-50"
              >
                Sign Out
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
