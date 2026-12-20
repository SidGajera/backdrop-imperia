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
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="font-display text-2xl font-medium text-ink">
          Quarantine & error alerts
        </h2>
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
      </div>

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
