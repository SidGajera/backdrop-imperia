import Image from "next/image";
import { cn } from "@/lib/cn";
import { siteConfig } from "@/lib/site-config";

type LogoProps = {
  tone?: "light" | "dark";
  priority?: boolean;
  className?: string;
};

const INTRINSIC_WIDTH = 2084;
const INTRINSIC_HEIGHT = 298;

export function Logo({
  tone = "light",
  priority = false,
  className,
}: LogoProps) {
  const src =
    tone === "dark"
      ? "/brand/logo-horizontal-light.png"
      : "/brand/logo-horizontal.png";

  return (
    <Image
      src={src}
      alt={siteConfig.brand.name}
      width={INTRINSIC_WIDTH}
      height={INTRINSIC_HEIGHT}
      priority={priority}
      sizes="(max-width: 640px) 170px, (max-width: 1024px) 200px, 240px"
      className={cn("w-auto", className ?? "h-[22px] sm:h-[26px] xl:h-[30px]")}
    />
  );
}
