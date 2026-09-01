"use client";

import { useState } from "react";
import { ChatInterface } from "@/components/chat";
import { IconChat, IconClose } from "./icons";

/**
 * Floating chat entry point for the Performance screen.
 * A fixed accent button (bottom-right) opens a right slide-over panel that
 * renders the existing ChatInterface unchanged. On small screens a backdrop
 * dims the page behind the panel.
 */
export function ChatDock() {
  const [open, setOpen] = useState(false);

  return (
    <>
      {/* Floating button */}
      {!open && (
        <button
          onClick={() => setOpen(true)}
          aria-label="Open AI assistant"
          className="fixed bottom-6 right-6 z-50 flex h-14 w-14 items-center justify-center rounded-full text-white shadow-lg transition-transform hover:scale-105"
          style={{ background: "var(--accent-500)" }}
        >
          <IconChat className="h-6 w-6" />
        </button>
      )}

      {/* Backdrop (mobile) */}
      {open && (
        <div
          className="fixed inset-0 z-40 bg-black/30 lg:bg-transparent lg:pointer-events-none"
          onClick={() => setOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Slide-over panel */}
      <div
        role="dialog"
        aria-label="AI Performance Assistant"
        className="fixed right-0 top-0 z-50 flex h-full w-full max-w-[400px] flex-col shadow-xl transition-transform duration-300"
        style={{
          background: "var(--surface)",
          borderLeft: "1px solid var(--border)",
          transform: open ? "translateX(0)" : "translateX(100%)",
        }}
      >
        <div
          className="flex items-center justify-between px-5"
          style={{ height: 60, borderBottom: "1px solid var(--border)" }}
        >
          <div className="flex items-center gap-2">
            <span
              className="flex h-8 w-8 items-center justify-center rounded-full"
              style={{ background: "var(--accent-50)", color: "var(--accent-500)" }}
            >
              <IconChat className="h-4 w-4" />
            </span>
            <div>
              <h2 className="text-sm font-semibold" style={{ color: "var(--text-primary)" }}>
                AI Assistant
              </h2>
              <p className="text-xs" style={{ color: "var(--text-secondary)" }}>
                Ask about your work and KPIs
              </p>
            </div>
          </div>
          <button
            onClick={() => setOpen(false)}
            aria-label="Close assistant"
            className="p-1.5 rounded-md"
            style={{ color: "var(--text-secondary)" }}
          >
            <IconClose className="h-5 w-5" />
          </button>
        </div>
        <div className="flex-1 overflow-hidden">
          {open && <ChatInterface />}
        </div>
      </div>
    </>
  );
}
