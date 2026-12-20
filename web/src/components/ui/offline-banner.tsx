"use client";

import { useEffect, useState } from "react";

export function OfflineBanner() {
  const [offline, setOffline] = useState(false);

  useEffect(() => {
    const sync = () => setOffline(!navigator.onLine);
    sync();
    window.addEventListener("online", sync);
    window.addEventListener("offline", sync);
    return () => {
      window.removeEventListener("online", sync);
      window.removeEventListener("offline", sync);
    };
  }, []);

  if (!offline) {
    return null;
  }

  return (
    <div
      role="status"
      className="flex flex-wrap items-center justify-center gap-3 bg-error px-4 py-2.5 text-center font-body text-[13.5px] text-ivory"
    >
      <span>You appear to be offline. Some store actions may not work until you reconnect.</span>
      <button
        type="button"
        onClick={() => window.location.reload()}
        className="min-h-[36px] rounded-[2px] border border-ivory/60 px-3 font-medium text-ivory hover:bg-ivory/10"
      >
        Retry
      </button>
    </div>
  );
}
