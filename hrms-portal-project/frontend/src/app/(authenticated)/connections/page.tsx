"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import type { KPIQuarterWithProgress } from "@/lib/types";
import { SourceCard, type ConnectionState } from "@/components/connections/SourceCard";
import { SourceActionButton } from "@/components/connections/SourceActionButton";

/* --------------------------------- icons -------------------------------- */
/* Brand logos served from /public/icons. Using <img> (no next/image config
   needed for static assets). object-contain keeps aspect ratio in the chip. */
function LogoImg({ src, alt, className = "" }: { src: string; alt: string; className?: string }) {
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={src} alt={alt} className={`h-5 w-5 object-contain ${className}`} />;
}
const JiraIcon = <LogoImg src="/icons/jira.png" alt="Jira" />;
const OutlookIcon = <LogoImg src="/icons/outlook.webp" alt="Outlook" />;
// Teams logo has extra padding around the mark — scale it up to zoom in.
const TeamsIcon = <LogoImg src="/icons/teams.png" alt="Microsoft Teams" className="scale-[1.7]" />;
const DocIcon = <LogoImg src="/icons/document.png" alt="Document" />;

interface MicrosoftStatus {
  connected: boolean;
  account: { email?: string | null; name?: string | null } | null;
}
interface MicrosoftTest {
  connected: boolean;
  user?: { display_name?: string; email?: string } | null;
  calendar?: { success: boolean; count: number };
  mail?: { success: boolean; count: number };
}

/**
 * Data Sources / Connections page.
 *
 * Shows the status of every external source the assistant pulls from to do its
 * work — Jira, Outlook (Microsoft Graph), Teams meetings (from the Microsoft
 * calendar), plus document uploads that feed KRA/KPI context. Wires real status
 * where a backend endpoint exists.
 */
export default function ConnectionsPage() {
  const [refreshKey, setRefreshKey] = useState(0);
  const [fetching, setFetching] = useState(false);
  const [fetchMsg, setFetchMsg] = useState<string | null>(null);

  const fetchData = useCallback(async () => {
    setFetching(true);
    setFetchMsg(null);
    try {
      const res = await api.post<SyncAllSummary>("/sync/all");
      const jiraNew = res.jira?.created ?? 0;
      const calNew = res.calendar?.created ?? 0;
      const total = res.todo_created ?? jiraNew + calNew;
      setFetchMsg(
        `Fetched ${total} task(s) into your list (Jira: ${jiraNew} new, Calendar: ${calNew} new).`
      );
      // Bump the refresh key so each card re-runs its load effect.
      setRefreshKey((k) => k + 1);
    } catch {
      setFetchMsg("Could not fetch data. Please try again.");
    } finally {
      setFetching(false);
    }
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900 dark:text-white">Data Sources</h1>
          <p className="text-sm text-gray-500 dark:text-gray-400">
            Connections the assistant uses to gather your work — and the documents
            that feed KRA/KPI context.
          </p>
        </div>
        <div className="flex flex-col items-stretch gap-1 sm:items-end">
          <button
            type="button"
            onClick={fetchData}
            disabled={fetching}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {fetching ? "Fetching…" : "Fetch Data"}
          </button>
          {fetchMsg && (
            <span className="text-xs text-gray-600 dark:text-gray-300">{fetchMsg}</span>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
        <JiraCard refreshKey={refreshKey} />
        <MicrosoftCard />
        <TeamsCard refreshKey={refreshKey} />
        <KpiCard refreshKey={refreshKey} />
      </div>
    </div>
  );
}

/* ------------------------------ sync types ------------------------------ */
interface SyncSummary {
  source: string;
  status: string;
  fetched?: number;
  created?: number;
  updated?: number;
  unchanged?: number;
  error?: string;
}

interface SyncAllSummary {
  jira?: SyncSummary;
  calendar?: SyncSummary;
  outlook?: SyncSummary;
  todo_created?: number;
  status: string;
}

interface SyncStatus {
  jira: unknown;
  outlook: unknown;
  calendar: unknown;
  todo_active_count?: number;
}

/* --------------------------------- Jira --------------------------------- */
function JiraCard({ refreshKey }: { refreshKey: number }) {
  const [state, setState] = useState<ConnectionState>("loading");
  const [count, setCount] = useState<number>(0);
  const [syncing, setSyncing] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    setState("loading");
    try {
      // Count reflects synced todo_tasks (not the live Jira API), so after a
      // DB truncate the card shows the real current state.
      const status = await api.get<SyncStatus>("/sync/status");
      setCount(status.todo_active_count ?? 0);
      setState("connected");
    } catch {
      setState("error");
    }
  }, []);

  const sync = useCallback(async () => {
    setSyncing(true);
    setMessage(null);
    try {
      const res = await api.post<SyncSummary>("/sync/jira");
      if (res.status === "error") {
        setMessage(res.error || "Sync failed.");
      } else {
        setMessage(
          `Synced ${res.fetched ?? 0} tickets — ${res.created ?? 0} new, ${res.updated ?? 0} updated.`
        );
      }
      await load();
    } catch {
      setMessage("Could not sync Jira.");
    } finally {
      setSyncing(false);
    }
  }, [load]);

  useEffect(() => {
    load();
  }, [load, refreshKey]);

  return (
    <SourceCard
      icon={JiraIcon}
      title="Jira"
      subtitle="Atlassian Cloud — tickets & story points"
      status={state}
      description="Pulls your assigned tickets and story points to build development tasks."
      stats={[{ value: count, label: "active tasks synced" }]}
    >
      <SourceActionButton onClick={sync} disabled={syncing}>
        {syncing ? "Syncing…" : "Sync Jira"}
      </SourceActionButton>
      {message && (
        <span className="w-full text-xs text-gray-600 dark:text-gray-300">{message}</span>
      )}
    </SourceCard>
  );
}

/* ------------------------------ Microsoft ------------------------------- */
function MicrosoftCard() {
  const [status, setStatus] = useState<MicrosoftStatus | null>(null);
  const [test, setTest] = useState<MicrosoftTest | null>(null);
  const [state, setState] = useState<ConnectionState>("loading");
  const [error, setError] = useState<string | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [syncMsg, setSyncMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    setState("loading");
    setError(null);
    try {
      const s = await api.get<MicrosoftStatus>("/microsoft/status");
      setStatus(s);
      setState(s.connected ? "connected" : "disconnected");
      if (s.connected) {
        try {
          setTest(await api.get<MicrosoftTest>("/microsoft/test"));
        } catch {
          /* diagnostics optional */
        }
      }
    } catch {
      setState("error");
      setError("Could not load Microsoft status.");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const connect = useCallback(async () => {
    try {
      const { auth_url } = await api.get<{ auth_url: string }>("/microsoft/auth/url");
      window.location.href = auth_url;
    } catch {
      setError("Could not start Microsoft sign-in.");
    }
  }, []);

  const disconnect = useCallback(async () => {
    try {
      await api.post("/microsoft/disconnect");
      await load();
    } catch {
      setError("Could not disconnect Microsoft.");
    }
  }, [load]);

  const syncEmails = useCallback(async () => {
    setSyncing(true);
    setSyncMsg(null);
    try {
      const res = await api.post<SyncSummary>("/sync/outlook");
      if (res.status === "error") {
        setSyncMsg(res.error || "Sync failed.");
      } else {
        setSyncMsg(
          `Synced ${res.fetched ?? 0} emails — ${res.created ?? 0} new, ${res.updated ?? 0} updated.`
        );
      }
    } catch {
      setSyncMsg("Could not sync emails.");
    } finally {
      setSyncing(false);
    }
  }, []);

  const connected = status?.connected;

  return (
    <SourceCard
      icon={OutlookIcon}
      title="Outlook"
      subtitle="Email integration (Microsoft Graph)"
      status={state}
      description={
        connected ? (
          <>
            Connected as{" "}
            <span className="font-medium text-gray-900 dark:text-white">
              {status?.account?.name || status?.account?.email}
            </span>
            . Uses delegated <strong>Mail.Read</strong> and <strong>Calendars.Read</strong>.
          </>
        ) : (
          <>
            Connect with Microsoft using delegated <strong>Mail.Read</strong> access.
            Sign in with your Microsoft account to authorise.
          </>
        )
      }
      stats={
        connected && test
          ? [
              { value: test.mail?.count ?? 0, label: "emails today" },
              { value: test.calendar?.count ?? 0, label: "calendar events" },
            ]
          : undefined
      }
    >
      {connected ? (
        <>
          <SourceActionButton accent onClick={syncEmails} disabled={syncing}>
            {syncing ? "Syncing…" : "Sync Emails"}
          </SourceActionButton>
          <SourceActionButton onClick={load}>Sync Now</SourceActionButton>
          <SourceActionButton onClick={disconnect}>Disconnect</SourceActionButton>
        </>
      ) : (
        <SourceActionButton accent icon={OutlookIcon} onClick={connect}>
          Connect Outlook
        </SourceActionButton>
      )}
      {syncMsg && (
        <span className="w-full text-xs text-gray-600 dark:text-gray-300">{syncMsg}</span>
      )}
      {error && (
        <span className="w-full text-xs text-red-600 dark:text-red-400">{error}</span>
      )}
    </SourceCard>
  );
}

/* -------------------------------- Teams --------------------------------- */
function TeamsCard({ refreshKey }: { refreshKey: number }) {
  const [state, setState] = useState<ConnectionState>("loading");
  const [count, setCount] = useState<number>(0);
  const [syncing, setSyncing] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    setState("loading");
    try {
      const s = await api.get<MicrosoftStatus>("/microsoft/status");
      if (!s.connected) {
        setState("disconnected");
        return;
      }
      // Teams meetings are derived from the Microsoft calendar's online meetings.
      try {
        const t = await api.get<MicrosoftTest>("/microsoft/test");
        setCount(t.calendar?.count ?? 0);
      } catch {
        /* ignore */
      }
      setState("connected");
    } catch {
      setState("error");
    }
  }, []);

  const syncCalendar = useCallback(async () => {
    setSyncing(true);
    setMessage(null);
    try {
      const res = await api.post<SyncSummary>("/sync/calendar");
      if (res.status === "error") {
        setMessage(res.error || "Sync failed.");
      } else {
        setMessage(
          `Synced ${res.fetched ?? 0} items — ${res.created ?? 0} new, ${res.updated ?? 0} updated.`
        );
      }
      await load();
    } catch {
      setMessage("Could not sync calendar.");
    } finally {
      setSyncing(false);
    }
  }, [load]);

  useEffect(() => {
    load();
  }, [load, refreshKey]);

  return (
    <SourceCard
      icon={TeamsIcon}
      title="Teams Meetings"
      subtitle="Online meetings via Microsoft Graph calendar"
      status={state}
      description={
        state === "disconnected"
          ? "Connect Outlook first — Teams meetings are read from your Microsoft calendar."
          : "Teams / online meetings are detected from your Microsoft 365 calendar events."
      }
      stats={state === "connected" ? [{ value: count, label: "calendar events scanned" }] : undefined}
    >
      {state === "connected" && (
        <SourceActionButton onClick={syncCalendar} disabled={syncing}>
          {syncing ? "Syncing…" : "Sync Calendar"}
        </SourceActionButton>
      )}
      <SourceActionButton onClick={load}>Refresh</SourceActionButton>
      {message && (
        <span className="w-full text-xs text-gray-600 dark:text-gray-300">{message}</span>
      )}
    </SourceCard>
  );
}

/* --------------------------------- KPI ---------------------------------- */
interface KpiUploadStatus {
  status: "no_data" | "data_synced";
  quarter_name: string | null;
  kpis: number;
}

interface KpiUploadResult {
  status: string;
  quarter_name: string;
  quarter_id: string;
  kpis_created: number;
  mandatory: number;
}

function KpiCard({ refreshKey }: { refreshKey: number }) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [state, setState] = useState<ConnectionState>("loading");
  const [total, setTotal] = useState<number>(0);
  const [completed, setCompleted] = useState<number>(0);
  const [quarter, setQuarter] = useState<string>("");
  // 'none' = nothing uploaded, 'uploaded' = transient while processing,
  // 'synced' = an active quarter is present.
  const [phase, setPhase] = useState<"none" | "uploaded" | "synced">("none");
  const [busy, setBusy] = useState<null | "uploading" | "processing">(null);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    setState("loading");
    try {
      const st = await api.get<KpiUploadStatus>("/kpis/upload-status");
      if (st.status === "no_data") {
        setPhase("none");
        setState("disconnected");
        setTotal(0);
        setCompleted(0);
        setQuarter("");
        return;
      }
      setPhase("synced");
      setQuarter(st.quarter_name || "");
      setTotal(st.kpis);
      // Enrich completed count from my-progress (correct plural endpoint).
      try {
        const p = await api.get<KPIQuarterWithProgress | null>("/kpis/my-progress");
        if (p) {
          setTotal(p.total_kpis);
          setCompleted(p.completed_kpis);
        }
      } catch {
        /* progress detail is optional */
      }
      setState("ready");
    } catch {
      setState("error");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load, refreshKey]);

  const onPick = () => inputRef.current?.click();

  const onChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = ""; // allow re-selecting the same file
    if (!file) return;

    setMessage(null);
    setPhase("uploaded");
    setBusy("uploading");

    try {
      const form = new FormData();
      form.append("file", file);

      const token =
        typeof window !== "undefined" ? localStorage.getItem("access_token") : null;
      const base = process.env.NEXT_PUBLIC_API_URL || "/api";

      setBusy("processing");
      const resp = await fetch(`${base}/kpis/upload-document`, {
        method: "POST",
        headers: token ? { Authorization: `Bearer ${token}` } : undefined,
        body: form,
      });

      if (!resp.ok) {
        let detail = "Upload failed.";
        try {
          const body = await resp.json();
          detail = body?.detail || detail;
        } catch {
          /* non-JSON error body */
        }
        throw new Error(detail);
      }

      const result = (await resp.json()) as KpiUploadResult;
      setMessage(`Synced ${result.kpis_created} KPIs for ${result.quarter_name}.`);
      await load();
    } catch (err) {
      setPhase("none");
      setMessage(err instanceof Error ? err.message : "Could not process document.");
      setState("disconnected");
    } finally {
      setBusy(null);
    }
  };

  const description =
    phase === "uploaded"
      ? "Document uploaded — processing…"
      : phase === "synced"
      ? `Data synced${quarter ? ` for ${quarter}` : ""}.`
      : "No data. Upload a KPI/KRA document (PDF, TXT, MD) to sync your goals.";

  return (
    <SourceCard
      icon={DocIcon}
      title="KRA / KPI Goals"
      subtitle="Quarterly objectives"
      status={state}
      description={description}
      stats={
        phase === "synced"
          ? [{ value: `${completed}/${total}`, label: "KPIs" }]
          : undefined
      }
    >
      <input
        ref={inputRef}
        type="file"
        accept=".pdf,.txt,.md"
        className="hidden"
        onChange={onChange}
      />
      <SourceActionButton accent icon={DocIcon} onClick={onPick} disabled={busy !== null}>
        {busy === "uploading"
          ? "Uploading…"
          : busy === "processing"
          ? "Processing…"
          : "Upload KPI/KRA"}
      </SourceActionButton>
      <a
        href="/performance"
        className="inline-flex items-center gap-1.5 rounded-md border border-gray-300 px-3 py-1.5 text-xs font-medium text-gray-700 hover:bg-gray-100 dark:border-navy-700 dark:text-gray-200 dark:hover:bg-navy-800"
      >
        View Progress
      </a>
      {message && (
        <span className="w-full text-xs text-gray-600 dark:text-gray-300">{message}</span>
      )}
    </SourceCard>
  );
}
