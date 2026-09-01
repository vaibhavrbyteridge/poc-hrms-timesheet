"use client";

import { useEffect, useRef, useState } from "react";
import type { PeriodFilter } from "./period";
import { getPeriodLabel } from "./period";
import { IconDots, IconRefresh, IconSparkle } from "./icons";

/**
 * Performance screen header: title + subtitle + period-scoped line, with a
 * neutral segmented [Weekly | Monthly] control, an optional "Manage KPIs"
 * toggle (managers only), and a compact overflow menu.
 */
export function PerformanceHeader({
  period,
  onPeriodChange,
  isManager,
  onManageKPIs,
  managingKPIs,
  onOverview,
  onRefresh,
  onRegenerateAI,
}: {
  period: PeriodFilter;
  onPeriodChange: (p: PeriodFilter) => void;
  isManager: boolean;
  onManageKPIs: () => void;
  managingKPIs: boolean;
  onOverview: () => void;
  onRefresh: () => void;
  onRegenerateAI: () => void;
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function onClickOutside(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    }
    if (menuOpen) document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, [menuOpen]);

  const menuItem =
    "flex w-full items-center gap-2 px-4 py-2 text-sm text-left hover:bg-[var(--accent-50)]";

  return (
    <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
      <div>
        <h1 className="text-[24px] font-bold" style={{ color: "var(--text-primary)" }}>
          My Performance
        </h1>
        <p className="text-sm" style={{ color: "var(--text-secondary)" }}>
          Your work, progress and performance at a glance.
        </p>
        <p className="mt-1 text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
          {getPeriodLabel(period)}
        </p>
      </div>

      <div className="flex items-center gap-3">
        {/* Segmented control */}
        <div
          className="flex items-center rounded-full p-1"
          style={{ background: "#EEF0F5", border: "1px solid var(--border)" }}
        >
          {(["weekly", "monthly"] as const).map((p) => {
            const active = period === p;
            return (
              <button
                key={p}
                onClick={() => onPeriodChange(p)}
                className="rounded-full px-4 py-1.5 text-sm font-medium transition-all capitalize"
                style={{
                  background: active ? "var(--surface)" : "transparent",
                  color: active ? "var(--text-primary)" : "var(--text-secondary)",
                  boxShadow: active ? "var(--card-shadow)" : "none",
                }}
              >
                {p}
              </button>
            );
          })}
        </div>

        {/* Manage KPIs (managers only) */}
        {isManager && (
          <button
            onClick={onManageKPIs}
            className={managingKPIs ? "ds-btn-primary" : "ds-btn-outline"}
          >
            Manage KPIs
          </button>
        )}

        {/* Overflow menu */}
        <div className="relative" ref={menuRef}>
          <button
            onClick={() => setMenuOpen((v) => !v)}
            aria-label="More options"
            aria-haspopup="menu"
            aria-expanded={menuOpen}
            className="ds-btn-outline h-9 w-9 !px-0"
          >
            <IconDots className="h-5 w-5" />
          </button>
          {menuOpen && (
            <div
              role="menu"
              className="absolute right-0 z-30 mt-1 w-56 overflow-hidden rounded-lg py-1"
              style={{ background: "var(--surface)", border: "1px solid var(--border)", boxShadow: "0 8px 24px rgba(20,27,61,0.12)" }}
            >
              <button
                role="menuitem"
                className={menuItem}
                style={{ color: "var(--text-primary)" }}
                onClick={() => {
                  setMenuOpen(false);
                  onOverview();
                }}
              >
                Overview
              </button>
              <button
                role="menuitem"
                className={menuItem}
                style={{ color: "var(--text-primary)" }}
                onClick={() => {
                  setMenuOpen(false);
                  onRefresh();
                }}
              >
                <IconRefresh className="h-4 w-4" /> Refresh
              </button>
              <button
                role="menuitem"
                className={menuItem}
                style={{ color: "var(--text-primary)" }}
                onClick={() => {
                  setMenuOpen(false);
                  onRegenerateAI();
                }}
              >
                <IconSparkle className="h-4 w-4" /> Regenerate AI Feedback
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
