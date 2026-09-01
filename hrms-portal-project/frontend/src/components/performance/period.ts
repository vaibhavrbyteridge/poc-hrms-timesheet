/**
 * Period + date helpers shared across the Performance screen.
 * Weekly range = current week (Mon..today); Monthly = 1st of month..today.
 * All formatting is deterministic (no locale surprises for date keys).
 */

export type PeriodFilter = "weekly" | "monthly";

export function toDateKey(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

/** Returns inclusive [start, end] date keys for the selected period. */
export function getPeriodRange(period: PeriodFilter, now: Date = new Date()): {
  start: string;
  end: string;
} {
  const end = toDateKey(now);
  if (period === "weekly") {
    // Monday of the current week
    const day = now.getDay(); // 0=Sun..6=Sat
    const diffToMonday = (day + 6) % 7; // days since Monday
    const monday = new Date(now);
    monday.setDate(now.getDate() - diffToMonday);
    return { start: toDateKey(monday), end };
  }
  // Monthly: first of the month
  const first = new Date(now.getFullYear(), now.getMonth(), 1);
  return { start: toDateKey(first), end };
}

/** Human label like "September 2026 · Monthly view" / "Week of Sep 8 · Weekly view". */
export function getPeriodLabel(period: PeriodFilter, now: Date = new Date()): string {
  if (period === "monthly") {
    const month = now.toLocaleDateString("en-US", { month: "long", year: "numeric" });
    return `${month} · Monthly view`;
  }
  const { start } = getPeriodRange(period, now);
  const startDate = new Date(start + "T00:00:00");
  const label = startDate.toLocaleDateString("en-US", { month: "short", day: "numeric" });
  return `Week of ${label} · Weekly view`;
}

/** Enumerate all date keys from start..end inclusive. */
export function enumerateDays(start: string, end: string): string[] {
  const out: string[] = [];
  const s = new Date(start + "T00:00:00");
  const e = new Date(end + "T00:00:00");
  for (let d = new Date(s); d <= e; d.setDate(d.getDate() + 1)) {
    out.push(toDateKey(d));
  }
  return out;
}

/** Short weekday+day label for a date key, e.g. "Mon 8". */
export function dayLabel(dateKey: string): string {
  const d = new Date(dateKey + "T00:00:00");
  return d.toLocaleDateString("en-US", { weekday: "short", day: "numeric" });
}

/** Compact day label for dense monthly charts, e.g. "8". */
export function dayNumber(dateKey: string): string {
  return String(new Date(dateKey + "T00:00:00").getDate());
}
