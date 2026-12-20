import Image from "next/image";
import logoHorizontalLight from "../../../public/brand/logo-horizontal-light-web.webp";
import logoHorizontalDark from "../../../public/brand/logo-horizontal-web.webp";
import { cn } from "@/lib/cn";
import { siteConfig } from "@/lib/site-config";

type LogoProps = {
  tone?: "light" | "dark";
  priority?: boolean;
  className?: string;
};

export function Logo({
  tone = "light",
  priority = false,
  className,
}: LogoProps) {
  const src = tone === "dark" ? logoHorizontalLight : logoHorizontalDark;

  return (
    <Image
      src={src}
      alt={siteConfig.brand.name}
      width={210}
      height={30}
      priority={priority}
      loading={priority ? "eager" : "lazy"}
      unoptimized
      className={cn(
        "aspect-[2084/298] w-auto",
        className ?? "h-[22px] sm:h-[26px] xl:h-[30px]",
      )}
    />
  );
}
