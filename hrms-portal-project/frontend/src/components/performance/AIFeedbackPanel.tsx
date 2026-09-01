"use client";

import { useState } from "react";
import { DsCard, StatusPill, Skeleton } from "@/components/shell/ui";
import type { AIFeedback } from "@/lib/types";
import { IconChevronDown, IconSparkle } from "./icons";

interface Section {
  key: string;
  title: string;
  items: string[];
  isSummary?: boolean;
  summaryText?: string;
}

function AccordionSection({
  section,
  openByDefault,
}: {
  section: Section;
  openByDefault: boolean;
}) {
  const [open, setOpen] = useState(openByDefault);
  const isEmpty = section.isSummary ? !section.summaryText : section.items.length === 0;

  return (
    <div style={{ borderBottom: "1px solid var(--border)" }}>
      <button
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between py-3 text-left"
        aria-expanded={open}
      >
        <span className="text-sm font-semibold" style={{ color: "var(--text-primary)" }}>
          {section.title}
        </span>
        <IconChevronDown
          className="h-4 w-4 transition-transform"
          style={{ color: "var(--text-secondary)", transform: open ? "rotate(180deg)" : "none" }}
        />
      </button>
      {open && (
        <div className="pb-3">
          {isEmpty ? (
            <p className="text-xs" style={{ color: "var(--text-secondary)" }}>
              Nothing to show.
            </p>
          ) : section.isSummary ? (
            <p className="text-sm" style={{ color: "var(--text-secondary)" }}>
              {section.summaryText}
            </p>
          ) : (
            <ul className="space-y-1.5">
              {section.items.map((it, i) => (
                <li key={i} className="flex gap-2 text-sm" style={{ color: "var(--text-secondary)" }}>
                  <span style={{ color: "var(--accent-500)" }}>•</span>
                  <span>{it}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}

export function AIFeedbackPanel({
  data,
  isGenerating,
  isGenerated,
  onRegenerate,
}: {
  data: AIFeedback;
  isGenerating: boolean;
  isGenerated: boolean;
  onRegenerate: () => void;
}) {
  const regenBtn = (
    <div className="flex items-center gap-2">
      <StatusPill tone="info" icon={<IconSparkle className="h-3 w-3" />}>
        AI
      </StatusPill>
      <button
        onClick={onRegenerate}
        disabled={isGenerating}
        aria-label="Regenerate AI feedback"
        title="Regenerate AI feedback"
        className="ds-btn-outline h-8 w-8 !px-0"
      >
        <IconSparkle className={`h-4 w-4 ${isGenerating ? "animate-pulse" : ""}`} />
      </button>
    </div>
  );

  const sections: Section[] = [
    { key: "summary", title: "Summary", items: [], isSummary: true, summaryText: data.summary },
    { key: "strengths", title: "Doing Well", items: data.strengths.slice(0, 3) },
    { key: "attention", title: "Needs Attention", items: data.areas_for_attention.slice(0, 3) },
    { key: "risks", title: "Risks", items: data.upcoming_risks.slice(0, 3) },
    { key: "actions", title: "Recommended Actions", items: data.recommended_actions.slice(0, 5) },
  ];

  return (
    <DsCard title="AI Performance Feedback" action={regenBtn}>
      {isGenerating ? (
        <div className="space-y-3">
          {[0, 1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-10 w-full" />
          ))}
        </div>
      ) : !isGenerated ? (
        <div className="flex flex-col items-center py-8 text-center">
          <IconSparkle className="mb-2 h-6 w-6" style={{ color: "var(--accent-500)" }} />
          <p className="mb-3 text-sm" style={{ color: "var(--text-secondary)" }}>
            Generate AI feedback for a summary of your strengths, risks and recommended actions.
          </p>
          <button onClick={onRegenerate} className="ds-btn-primary">
            <IconSparkle className="h-4 w-4" />
            Generate AI Feedback
          </button>
        </div>
      ) : (
        <div>
          {/* AI Priority — the single most important takeaway, always visible */}
          {data.ai_priority && (
            <div
              className="mb-3 rounded-lg p-3"
              style={{ background: "var(--accent-50)", borderLeft: "3px solid var(--accent-500)" }}
            >
              <div className="mb-1 flex items-center gap-1.5 text-xs font-semibold" style={{ color: "var(--accent-600)" }}>
                <IconSparkle className="h-3.5 w-3.5" />
                AI PRIORITY
              </div>
              <p className="text-sm" style={{ color: "var(--text-primary)" }}>
                {data.ai_priority}
              </p>
            </div>
          )}
          {sections.map((s, idx) => (
            <AccordionSection key={s.key} section={s} openByDefault={idx <= 1} />
          ))}
        </div>
      )}
    </DsCard>
  );
}
