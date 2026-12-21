"use client";

export type FormErrorState = {
  summary: string;
  requestId?: string | null;
  status?: number;
};

export function FormErrorSummary({ error }: { error: FormErrorState | null }) {
  if (!error) return null;
  const showRequestId = Boolean(error.requestId && (error.status ?? 0) >= 500);
  return (
    <div
      role="alert"
      aria-live="assertive"
      className="rounded-[2px] border border-error/50 bg-error/5 px-4 py-3 font-body text-[14px] text-error"
    >
      <p className="font-medium">{error.summary}</p>
      {showRequestId ? (
        <p className="mt-1 text-[12px] text-muted">Reference ID: {error.requestId}</p>
      ) : null}
    </div>
  );
}
