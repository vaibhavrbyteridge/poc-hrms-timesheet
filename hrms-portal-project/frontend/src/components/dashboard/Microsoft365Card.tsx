"use client";

import { useCallback, useState } from "react";
import { api } from "@/lib/api";
import { useApiData } from "./useApiData";
import { Skeleton } from "@/components/shell/ui";

interface MsStatus {
  connected: boolean;
  account: { email?: string | null; name?: string | null } | null;
}

/**
 * Microsoft 365 / Outlook connection card. Single-row: icon chip + label on the
 * left, live connection status on the right. Uses the real /microsoft status API.
 */
export function Microsoft365Card() {
  const fetcher = useCallback(() => api.get<MsStatus>("/microsoft/status"), []);
  const { data, loading, error, reload } = useApiData(fetcher);
  const [busy, setBusy] = useState(false);

  const connect = async () => {
    try {
      const { auth_url } = await api.get<{ auth_url: string }>("/microsoft/auth/url");
      window.location.href = auth_url;
    } catch {
      /* handled by error state below */
    }
  };

  const disconnect = async () => {
    setBusy(true);
    try {
      await api.post("/microsoft/disconnect");
      await reload();
    } finally {
      setBusy(false);
    }
  };

  const connected = data?.connected;

  return (
    <div className="ds-card px-5 py-4 flex items-center gap-4">
      {/* Icon chip — Microsoft 365 logo */}
      <span className="flex h-10 w-10 shrink-0 items-center justify-center overflow-hidden rounded-lg bg-white border border-[var(--border)]">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/icons/microsoft365.jpg" alt="Microsoft 365" className="h-full w-full object-contain p-1" />
      </span>

      <div className="min-w-0 flex-1">
        <p className="text-sm font-semibold text-[var(--text-primary)]">Microsoft 365 / Outlook</p>
        {loading ? (
          <Skeleton className="h-3.5 w-40 mt-1" />
        ) : error ? (
          <p className="text-xs text-[var(--text-secondary)]">
            Microsoft 365 connection unavailable.{" "}
            <button onClick={reload} className="ds-link text-xs">Retry</button>
          </p>
        ) : connected ? (
          <p className="text-xs text-[var(--text-secondary)] truncate">
            Signed in as {data?.account?.email || data?.account?.name || "your account"}
          </p>
        ) : (
          <p className="text-xs text-[var(--text-secondary)]">Not connected</p>
        )}
      </div>

      {/* Right: status + action */}
      {!loading && !error && (
        <div className="flex items-center gap-3 shrink-0">
          {connected ? (
            <>
              <span className="inline-flex items-center gap-1.5 text-sm font-medium" style={{ color: "var(--success)" }}>
                <span className="h-2 w-2 rounded-full" style={{ background: "var(--success)" }} />
                Connected
              </span>
              <button
                onClick={disconnect}
                disabled={busy}
                className="ds-btn-outline h-8 text-xs hover:!text-[var(--danger)] hover:!border-[var(--danger)]"
              >
                {busy ? "…" : "Disconnect"}
              </button>
            </>
          ) : (
            <button onClick={connect} className="ds-btn-primary h-8 text-xs">
              Connect
            </button>
          )}
        </div>
      )}
    </div>
  );
}
