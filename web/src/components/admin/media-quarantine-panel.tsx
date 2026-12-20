"use client";

import { useEffect, useState } from "react";
import { adminFetch } from "@/lib/admin-client";
import { API_ROUTES } from "@/lib/api-routes";

type QuarantineItem = {
  id: number;
  public_id: string | null;
  storage_key: string;
  kind: string;
  mime: string;
  alt_text: string;
  status: string;
  created_at: string | null;
};

type QuarantinePayload = {
  items: QuarantineItem[];
  total: number;
  alerts: {
    media_404_last_60s: number;
    media_404_threshold: number;
    api_5xx_last_60s: number;
    api_5xx_threshold: number;
  };
};

export function MediaQuarantinePanel() {
  const [data, setData] = useState<QuarantinePayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [regenBusy, setRegenBusy] = useState(false);
  const [regenMsg, setRegenMsg] = useState<string | null>(null);

  async function handleRegeneratePreviews() {
    setRegenBusy(true);
    setRegenMsg(null);
    try {
      const res = await adminFetch<{ status: string; counts: Record<string, number> }>(
        `${API_ROUTES.adminMedia}/regenerate-previews`,
        { method: "POST" },
      );
      setRegenMsg(
        `Regenerated previews: ${res.counts.products ?? 0} products, ${res.counts.collections ?? 0} collections, ${res.counts.guides ?? 0} guides, ${res.counts.static ?? 0} static.`,
      );
    } catch {
      setRegenMsg("Could not regenerate previews.");
    } finally {
      setRegenBusy(false);
    }
  }

  useEffect(() => {
    let active = true;
    adminFetch<QuarantinePayload>(`${API_ROUTES.adminMedia}/quarantine`)
      .then((res) => {
        if (active) setData(res);
      })
      .catch(() => {
        if (active) setError("Could not load quarantine status.");
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <section className="rounded-[2px] border border-rule bg-white p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-display text-2xl font-medium text-ink">
          Quarantine & error alerts
        </h2>
        <div className="flex flex-wrap items-center gap-4">
          {data ? (
            <div className="flex flex-wrap gap-4 font-body text-xs text-muted">
              <span>
                Media 404 (60s):{" "}
                <strong className="text-ink">
                  {data.alerts.media_404_last_60s} / {data.alerts.media_404_threshold}
                </strong>
              </span>
              <span>
                API 5xx (60s):{" "}
                <strong className="text-ink">
                  {data.alerts.api_5xx_last_60s} / {data.alerts.api_5xx_threshold}
                </strong>
              </span>
            </div>
          ) : null}
          <button
            type="button"
            disabled={regenBusy}
            onClick={handleRegeneratePreviews}
            className="min-h-[40px] rounded-[2px] border border-ink bg-ivory px-3 font-body text-xs font-medium text-ink hover:bg-linen disabled:opacity-50"
          >
            {regenBusy ? "Regenerating..." : "Regenerate previews"}
          </button>
        </div>
      </div>
      {regenMsg ? (
        <p className="mt-2 font-body text-xs text-muted">{regenMsg}</p>
      ) : null}

      {error ? (
        <p className="mt-3 text-sm text-error">{error}</p>
      ) : !data ? (
        <p className="mt-3 text-sm text-muted">Checking quarantine queue...</p>
      ) : data.items.length === 0 ? (
        <p className="mt-3 text-sm text-muted">
          No quarantined media assets. Pipeline jobs and retries are owned by Step 24.
        </p>
      ) : (
        <ul className="mt-3 divide-y divide-rule text-sm">
          {data.items.map((item) => (
            <li key={item.id} className="flex items-center justify-between gap-4 py-2">
              <span className="truncate font-mono text-xs text-ink">{item.storage_key}</span>
              <span className="shrink-0 text-xs text-error">{item.status}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
