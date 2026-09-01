"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const navItems = [
  { href: "/", label: "Dashboard" },
  { href: "/chat", label: "AI Assistant" },
  { href: "/timesheets", label: "Timesheets" },
  { href: "/performance", label: "Performance" },
  { href: "/connections", label: "Data Sources" },
  { href: "/admin", label: "Admin" },
];

/**
 * White horizontal primary navigation (44px) below the masthead.
 * Active item: accent text + 2px accent underline (no filled tab).
 */
export function PrimaryNav() {
  const pathname = usePathname();

  return (
    <nav
      className="h-11 bg-white border-b overflow-x-auto"
      style={{ borderColor: "var(--border)" }}
      aria-label="Primary"
    >
      <div className="mx-auto max-w-[1280px] px-4 sm:px-6 h-full">
        <ul className="flex h-full items-stretch gap-1">
          {navItems.map((item) => {
            const isActive =
              item.href === "/"
                ? pathname === "/"
                : pathname.startsWith(item.href);
            return (
              <li key={item.href} className="flex">
                <Link
                  href={item.href}
                  aria-current={isActive ? "page" : undefined}
                  className="relative flex items-center px-3 text-sm font-medium whitespace-nowrap transition-colors"
                  style={{
                    color: isActive ? "var(--accent-500)" : "var(--text-secondary)",
                  }}
                >
                  {item.label}
                  {isActive && (
                    <span
                      className="absolute inset-x-2 bottom-0 h-0.5 rounded-full"
                      style={{ background: "var(--accent-500)" }}
                    />
                  )}
                </Link>
              </li>
            );
          })}
        </ul>
      </div>
    </nav>
  );
}
