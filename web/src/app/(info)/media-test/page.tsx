import type { Metadata } from "next";
import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { buttonClasses } from "@/components/ui/button";
import { Container } from "@/components/ui/container";
import { Eyebrow } from "@/components/ui/eyebrow";
import { API_ROUTES } from "@/lib/api-routes";
import { getServerApiInternalUrl } from "@/lib/env";
import { MediaImage } from "@/components/ui/media-image";
import { getMediaCdnBaseUrl, getMediaMainUrl, getMediaThumbUrl } from "@/lib/media-loader";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Media pipeline test",
  robots: {
    index: false,
    follow: false,
  },
};

type MediaAssetRecord = {
  id: number;
  object_key: string;
  main_storage_key?: string | null;
  thumb_storage_key?: string | null;
  webp_quality?: number | null;
  ssim_score?: number | null;
  quality_flagged?: boolean;
  public_url: string;
  thumb_url?: string | null;
  asset_type: "image" | "video";
  mime_type: string;
  width: number | null;
  height: number | null;
  duration_seconds: number | null;
  alt_text: string;
  blur_data_url: string | null;
  status: string;
};

async function fetchMediaAssets(): Promise<{ assets: MediaAssetRecord[]; error: string | null }> {
  const apiBase = getServerApiInternalUrl();

  try {
    const response = await fetch(`${apiBase}${API_ROUTES.mediaAssets}`, {
      cache: "no-store",
    });
    if (!response.ok) {
      return { assets: [], error: `API responded with status ${response.status}` };
    }
    const assets = (await response.json()) as MediaAssetRecord[];
    return { assets, error: null };
  } catch {
    return {
      assets: [],
      error: `Could not reach API at ${apiBase}. Start the API server to load registered media assets.`,
    };
  }
}

export default async function MediaTestPage() {
  const { assets, error } = await fetchMediaAssets();
  const cdnBase = getMediaCdnBaseUrl();

  return (
    <section className="py-14 lg:py-20">
      <Container>
        <div className="flex flex-col gap-4 border-b border-rule pb-8 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <Eyebrow>Step 3 Verification</Eyebrow>
            <h1 className="mt-4 font-display text-[44px] font-medium leading-[1.02] tracking-[-0.02em] text-ink sm:text-[56px]">
              Media pipeline test
            </h1>
            <p className="mt-3 max-w-[640px] font-body text-[15px] text-muted">
              Serving single-format WebP (main + 480px thumb) and inline base64 blur placeholders
              from{" "}
              <code className="rounded-[2px] bg-linen px-1.5 py-0.5 text-[13px] text-ink">
                {cdnBase}
              </code>
              . This page is marked noindex for local verification.
            </p>
          </div>
          <Link href="/" className={buttonClasses({ variant: "outline", size: "compact" })}>
            Back home
          </Link>
        </div>

        {error ? (
          <div className="mt-8 rounded-[2px] border border-rule bg-linen p-6">
            <p className="font-body text-[15px] text-ink">{error}</p>
          </div>
        ) : assets.length === 0 ? (
          <div className="mt-8 rounded-[2px] border border-rule bg-linen p-6">
            <p className="font-body text-[15px] text-ink">
              No media assets registered yet. Drop a photo into{" "}
              <code className="rounded-[2px] bg-ivory px-1.5 py-0.5 text-[13px]">
                media/originals
              </code>{" "}
              and run{" "}
              <code className="rounded-[2px] bg-ivory px-1.5 py-0.5 text-[13px]">
                api\.venv\Scripts\python.exe media\processing\process_media.py
              </code>
              .
            </p>
          </div>
        ) : (
          <div className="mt-10 space-y-14">
            {assets.map((asset) => {
              const mainKey = asset.main_storage_key ?? asset.object_key;
              const thumbKey = asset.thumb_storage_key ?? asset.object_key;

              return (
                <article
                  key={asset.id}
                  className="rounded-[2px] border border-rule bg-linen p-6 lg:p-8"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="ink">{asset.asset_type}</Badge>
                    <Badge variant="ivory">{asset.mime_type}</Badge>
                    <Badge variant="gold">
                      {asset.width ?? "?"} x {asset.height ?? "?"} px
                    </Badge>
                    {asset.webp_quality ? (
                      <Badge variant="outline">Q{asset.webp_quality}</Badge>
                    ) : null}
                    {asset.ssim_score != null ? (
                      <Badge variant="outline">SSIM {asset.ssim_score.toFixed(4)}</Badge>
                    ) : null}
                  </div>

                  <h2 className="mt-4 font-display text-[32px] font-medium leading-[1.08] text-ink">
                    {asset.alt_text}
                  </h2>
                  <p className="mt-1 font-body text-[13px] text-muted">
                    Main: <code>{mainKey}</code>
                  </p>

                  {asset.asset_type === "image" ? (
                    <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-12">
                      <div className="lg:col-span-7">
                        <p className="mb-2 font-body text-[12.5px] font-medium uppercase tracking-[1.4px] text-gold-text">
                          Main WebP ({getMediaMainUrl(mainKey)})
                        </p>
                        <div className="overflow-hidden rounded-[2px] border border-rule bg-placeholder">
                          <MediaImage
                            objectKey={mainKey}
                            variant="main"
                            alt={asset.alt_text}
                            width={asset.width ?? 1280}
                            height={asset.height ?? 960}
                            blurDataURL={asset.blur_data_url ?? undefined}
                            className="h-auto w-full object-cover"
                          />
                        </div>
                      </div>

                      <div className="space-y-6 lg:col-span-5">
                        <div>
                          <p className="mb-2 font-body text-[12.5px] font-medium uppercase tracking-[1.4px] text-gold-text">
                            Thumb WebP 480px ({getMediaThumbUrl(thumbKey)})
                          </p>
                          <div className="overflow-hidden rounded-[2px] border border-rule bg-placeholder">
                            <MediaImage
                              objectKey={thumbKey}
                              variant="thumb"
                              alt={`${asset.alt_text} thumbnail`}
                              width={480}
                              height={480}
                              blurDataURL={asset.blur_data_url ?? undefined}
                              className="aspect-[4/3] w-full object-cover"
                            />
                          </div>
                        </div>

                        <div>
                          <p className="mb-2 font-body text-[12.5px] font-medium uppercase tracking-[1.4px] text-gold-text">
                            Inline MySQL blur placeholder
                          </p>
                          {asset.blur_data_url ? (
                            <div className="overflow-hidden rounded-[2px] border border-rule bg-placeholder">
                              {/* eslint-disable-next-line @next/next/no-img-element */}
                              <img
                                src={asset.blur_data_url}
                                alt={`${asset.alt_text} blur placeholder`}
                                className="aspect-[4/3] w-full object-cover"
                              />
                            </div>
                          ) : null}
                        </div>
                      </div>
                    </div>
                  ) : null}
                </article>
              );
            })}
          </div>
        )}
      </Container>
    </section>
  );
}
