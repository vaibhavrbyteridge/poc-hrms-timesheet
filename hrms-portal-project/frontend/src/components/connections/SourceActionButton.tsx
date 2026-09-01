"use client";

import type { ButtonHTMLAttributes, ReactNode } from "react";

/**
 * Small pill button used in the footer of a SourceCard.
 * `accent` = primary/green action; default = neutral outline.
 */
export function SourceActionButton({
  children,
  icon,
  accent = false,
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  icon?: ReactNode;
  accent?: boolean;
}) {
  const base =
    "inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-400 disabled:opacity-50 disabled:cursor-not-allowed";
  const styles = accent
    ? "bg-emerald-600 text-white hover:bg-emerald-700"
    : "border border-gray-300 text-gray-700 hover:bg-gray-100 dark:border-navy-700 dark:text-gray-200 dark:hover:bg-navy-800";

  return (
    <button className={`${base} ${styles} ${className}`} type="button" {...props}>
      {icon}
      {children}
    </button>
  );
}
