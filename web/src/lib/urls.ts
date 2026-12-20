/**
 * Dedicated frontend URL builder (PROMPT.md section 1.4).
 *
 * This file and `api/app/core/urls.py` are the ONLY two files in the repository
 * allowed to build application or media URLs by joining a base URL with a path/key.
 * All base values come strictly from `web/src/lib/env.ts`.
 */

import { getBrowserApiBaseUrl, getMediaBaseUrl, publicEnv } from "@/lib/env";

function joinUrl(base: string, path: string): string {
  const cleanBase = base.replace(/\/+$/, "");
  const cleanPath = path.replace(/^\/+/, "");
  if (!cleanBase) {
    return cleanPath ? `/${cleanPath}` : "/";
  }
  return cleanPath ? `${cleanBase}/${cleanPath}` : cleanBase;
}

export function mediaUrl(storageKey: string): string {
  const cleanKey = storageKey.trim().replace(/^\/+/, "").toLowerCase();
  return joinUrl(getMediaBaseUrl(), cleanKey);
}

export function siteUrl(path = ""): string {
  return joinUrl(publicEnv.NEXT_PUBLIC_SITE_URL, path);
}

export function apiUrl(path = ""): string {
  return joinUrl(getBrowserApiBaseUrl(), path);
}

export function adminUrl(path = ""): string {
  return joinUrl(publicEnv.NEXT_PUBLIC_SITE_URL, `/admin/${path.replace(/^\/+/, "")}`);
}
