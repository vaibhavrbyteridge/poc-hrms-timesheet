"use client";

/**
 * Inline-SVG charts for the Performance screen.
 * No chart library is installed — every chart here is hand-drawn SVG using
 * design-system color tokens (var(--accent-500) etc.). Charts are responsive
 * via viewBox + width:100%.
 */
import { useId } from "react";

/* ------------------------------------------------------------------ */
/* Daily hours bar chart (with target line + semantic colors)          */
/* ------------------------------------------------------------------ */
export interface DailyBar {
  label: string;
  hours: number;
}

function hoursColor(h: number): string {
  if (h <= 0) return "#E4E7F0"; // no data - border color
  if (h > 10) return "var(--danger)";
  if (h < 6) return "var(--warning)";
  if (h >= 8) return "var(--success)";
  return "var(--accent-500)"; // 6-8h
}

export function DailyHoursChart({ bars, target = 8 }: { bars: DailyBar[]; target?: number }) {
  const W = 520;
  const H = 200;
  const padX = 30;
  const padTop = 16;
  const padBottom = 26;
  const innerW = W - padX * 2;
  const innerH = H - padTop - padBottom;

  const maxH = Math.max(target, ...bars.map((b) => b.hours), 10);
  const yFor = (v: number) => padTop + innerH - (innerH * v) / maxH;
  const n = bars.length || 1;
  const slot = innerW / n;
  const barW = Math.min(slot * 0.6, 26);

  const showEvery = n > 12 ? Math.ceil(n / 12) : 1;

  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Daily hours logged">
      {/* y gridlines */}
      {[0, maxH / 2, maxH].map((g, i) => (
        <g key={i}>
          <line x1={padX} x2={W - padX} y1={yFor(g)} y2={yFor(g)} stroke="var(--border)" strokeWidth={1} />
          <text x={padX - 6} y={yFor(g) + 3} textAnchor="end" fontSize="9" fill="var(--text-secondary)">
            {Math.round(g)}
          </text>
        </g>
      ))}

      {/* target line */}
      <line
        x1={padX}
        x2={W - padX}
        y1={yFor(target)}
        y2={yFor(target)}
        stroke="var(--accent-600)"
        strokeWidth={1.5}
        strokeDasharray="5 3"
      />
      <text x={W - padX} y={yFor(target) - 4} textAnchor="end" fontSize="9" fill="var(--accent-600)">
        {target}h target
      </text>

      {/* bars */}
      {bars.map((b, i) => {
        const cx = padX + slot * i + slot / 2;
        const h = b.hours <= 0 ? 0 : innerH - (yFor(b.hours) - padTop);
        return (
          <g key={i}>
            <rect
              x={cx - barW / 2}
              y={b.hours <= 0 ? yFor(0) - 2 : yFor(b.hours)}
              width={barW}
              height={b.hours <= 0 ? 2 : h}
              rx={2}
              fill={hoursColor(b.hours)}
            >
              <title>{`${b.label}: ${b.hours.toFixed(2)}h`}</title>
            </rect>
            {i % showEvery === 0 && (
              <text x={cx} y={H - 8} textAnchor="middle" fontSize="9" fill="var(--text-secondary)">
                {b.label}
              </text>
            )}
          </g>
        );
      })}
    </svg>
  );
}

/* ------------------------------------------------------------------ */
/* Donut chart (time by source)                                        */
/* ------------------------------------------------------------------ */
export interface DonutSlice {
  label: string;
  value: number;
  color: string;
  percentage: number;
}

export function DonutChart({ slices, centerLabel, centerSub }: { slices: DonutSlice[]; centerLabel: string; centerSub: string }) {
  const size = 180;
  const stroke = 26;
  const r = (size - stroke) / 2;
  const cx = size / 2;
  const cy = size / 2;
  const circumference = 2 * Math.PI * r;
  const total = slices.reduce((s, x) => s + x.value, 0) || 1;
  const gradId = useId();

  let offset = 0;
  const arcs = slices.map((s) => {
    const frac = s.value / total;
    const len = frac * circumference;
    const arc = {
      color: s.color || "var(--accent-500)",
      dash: `${len} ${circumference - len}`,
      dashoffset: -offset,
      key: s.label,
    };
    offset += len;
    return arc;
  });

  return (
    <div className="flex flex-col items-center gap-4 sm:flex-row sm:items-center sm:gap-6" aria-hidden={false}>
      <svg viewBox={`0 0 ${size} ${size}`} width={size} height={size} role="img" aria-label="Time by source">
        <circle cx={cx} cy={cy} r={r} fill="none" stroke="var(--border)" strokeWidth={stroke} opacity={0.4} />
        {arcs.map((a) => (
          <circle
            key={a.key + gradId}
            cx={cx}
            cy={cy}
            r={r}
            fill="none"
            stroke={a.color}
            strokeWidth={stroke}
            strokeDasharray={a.dash}
            strokeDashoffset={a.dashoffset}
            transform={`rotate(-90 ${cx} ${cy})`}
          />
        ))}
        <text x={cx} y={cy - 2} textAnchor="middle" fontSize="22" fontWeight="700" fill="var(--text-primary)">
          {centerLabel}
        </text>
        <text x={cx} y={cy + 16} textAnchor="middle" fontSize="10" fill="var(--text-secondary)">
          {centerSub}
        </text>
      </svg>
      <ul className="flex-1 space-y-2">
        {slices.map((s) => (
          <li key={s.label} className="flex items-center justify-between gap-3 text-sm">
            <span className="inline-flex items-center gap-2" style={{ color: "var(--text-primary)" }}>
              <span className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: s.color || "var(--accent-500)" }} />
              {s.label}
            </span>
            <span className="tabular-nums" style={{ color: "var(--text-secondary)" }}>
              {s.value.toFixed(1)}h · {Math.round(s.percentage)}%
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Horizontal progress bar                                             */
/* ------------------------------------------------------------------ */
export function ProgressBar({
  value,
  max,
  color = "var(--accent-500)",
  track = "#EEF0F5",
}: {
  value: number;
  max: number;
  color?: string;
  track?: string;
}) {
  const pct = max > 0 ? Math.max(0, Math.min(100, (value / max) * 100)) : 0;
  return (
    <div className="h-2 w-full rounded-full" style={{ background: track }}>
      <div className="h-2 rounded-full" style={{ width: `${pct}%`, background: color, transition: "width .3s ease" }} />
    </div>
  );
}
