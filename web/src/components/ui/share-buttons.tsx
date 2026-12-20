"use client";

import { useState } from "react";
import { Icon } from "@/components/ui/icon";
import { whatsappLink } from "@/lib/site-config";
import { siteUrl } from "@/lib/urls";

type ShareButtonsProps = {
  title: string;
  path: string;
  sizeLabel?: string;
};

export function ShareButtons({ title, path, sizeLabel }: ShareButtonsProps) {
  const [copied, setCopied] = useState(false);
  const fullUrl = siteUrl(path);
  const waText = sizeLabel
    ? `Look at ${title} (${sizeLabel}) from Backdrop Imperia: ${fullUrl}`
    : `Look at ${title} from Backdrop Imperia: ${fullUrl}`;

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(fullUrl);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-2.5">
      <a
        href={whatsappLink(waText)}
        target="_blank"
        rel="noopener noreferrer"
        className="inline-flex min-h-[44px] items-center gap-2 rounded-[2px] border border-rule bg-ivory px-3.5 font-body text-[13.5px] font-medium text-ink transition-colors hover:border-ink hover:bg-linen focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
      >
        <Icon name="whatsapp-support" size={18} className="text-ink" />
        <span>Share on WhatsApp</span>
      </a>
      <button
        type="button"
        onClick={copyLink}
        className="inline-flex min-h-[44px] items-center rounded-[2px] border border-rule bg-ivory px-3.5 font-body text-[13.5px] font-medium text-ink transition-colors hover:border-ink hover:bg-linen focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
      >
        {copied ? "Link copied" : "Copy link"}
      </button>
    </div>
  );
}
