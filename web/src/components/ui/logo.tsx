import Image from "next/image";
import logoHorizontalLight from "../../../public/brand/logo-horizontal-light.png";
import logoHorizontalDark from "../../../public/brand/logo-horizontal.png";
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
      priority={priority}
      unoptimized
      className={cn("w-auto", className ?? "h-[22px] sm:h-[26px] xl:h-[30px]")}
    />
  );
}
