"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";

interface MicrosoftStatus {
  connected: boolean;
  account: { email?: string | null; name?: string | null } | null;
}

/**
 * Minimal Microsoft 365 / Outlook connection card.
 *
 * - Shows whether the current user has connected their real Microsoft account.
 * - "Connect Microsoft" starts the delegated OAuth flow via the backend.
 *
 * This intentionally reuses the existing Card/Button UI and does not introduce
 * a new settings system.
 */
export function MicrosoftConnectionCard() {
  const [status, setStatus] = useState<MicrosoftStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadStatus = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await api.get<MicrosoftStatus>("/microsoft/status");
      setStatus(result);
    } catch {
      setError("Could not load Microsoft connection status.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadStatus();
  }, [loadStatus]);

  const handleConnect = useCallback(async () => {
    try {
      const { auth_url } = await api.get<{ auth_url: string }>(
        "/microsoft/auth/url"
      );
      window.location.href = auth_url;
    } catch {
      setError("Could not start Microsoft sign-in.");
    }
  }, []);

  const handleDisconnect = useCallback(async () => {
    try {
      await api.post("/microsoft/disconnect");
      await loadStatus();
    } catch {
      setError("Could not disconnect Microsoft.");
    }
  }, [loadStatus]);

  return (
    <Card>
      <CardHeader>
        <h2 className="text-lg font-semibold text-navy-900">
          Microsoft 365 / Outlook
        </h2>
      </CardHeader>
      <CardContent>
        {loading ? (
          <p className="text-gray-500 text-sm">Checking connection…</p>
        ) : (
          <div className="space-y-3">
            <div className="flex items-center gap-2">
              <span
                className={`inline-block h-2.5 w-2.5 rounded-full ${
                  status?.connected ? "bg-green-500" : "bg-gray-300"
                }`}
                aria-hidden
              />
              <span className="text-sm font-medium text-gray-900">
                {status?.connected ? "Connected" : "Not connected"}
              </span>
            </div>

            {status?.connected && status.account?.email && (
              <p className="text-sm text-gray-600">
                Signed in as {status.account.name || status.account.email} (
                {status.account.email})
              </p>
            )}

            {error && <p className="text-sm text-red-600">{error}</p>}

            <div className="flex gap-2">
              {status?.connected ? (
                <Button variant="secondary" size="sm" onClick={handleDisconnect}>
                  Disconnect
                </Button>
              ) : (
                <Button variant="primary" size="sm" onClick={handleConnect}>
                  Connect Microsoft
                </Button>
              )}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
