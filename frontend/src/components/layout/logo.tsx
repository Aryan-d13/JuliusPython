import React from "react";
import Link from "next/link";
import { cn } from "@/lib/utils";

interface LogoProps {
  className?: string;
  size?: "sm" | "default" | "lg";
  href?: string;
}

export function Logo({ className, size = "default", href = "/" }: LogoProps) {
  const iconSizes = {
    sm: "h-5 w-5",
    default: "h-7 w-7",
    lg: "h-9 w-9",
  };

  const textSizes = {
    sm: "text-base",
    default: "text-xl",
    lg: "text-2xl",
  };

  const content = (
    <div className={cn("inline-flex items-center gap-2.5 select-none group cursor-pointer", className)}>
      {/* Red Stylized Play Triangle Icon */}
      <div className={cn("relative flex items-center justify-center shrink-0", iconSizes[size])}>
        <svg
          viewBox="0 0 28 28"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          className="w-full h-full drop-shadow-[0_0_12px_rgba(239,68,68,0.6)] group-hover:drop-shadow-[0_0_18px_rgba(239,68,68,0.85)] transition-all duration-200"
        >
          {/* Main Play Glyph */}
          <path
            d="M6 4.5C6 3.1 7.6 2.25 8.8 3.0L22.8 11.5C23.9 12.2 23.9 13.8 22.8 14.5L8.8 23.0C7.6 23.75 6 22.9 6 21.5V4.5Z"
            fill="url(#julius-logo-grad)"
          />
          <defs>
            <linearGradient id="julius-logo-grad" x1="6" y1="3" x2="24" y2="22" gradientUnits="userSpaceOnUse">
              <stop stopColor="#FF4B4B" />
              <stop offset="1" stopColor="#DC2626" />
            </linearGradient>
          </defs>
        </svg>
      </div>

      {/* Brand Text */}
      <div className="flex items-center gap-2">
        <span className={cn("font-bold tracking-tight text-white", textSizes[size])}>
          Julius
        </span>
        <span className="rounded-full border border-red-500/30 bg-red-500/10 px-2 py-0.5 text-[10px] font-semibold text-red-400">
          Beta
        </span>
      </div>
    </div>
  );

  if (href) {
    return <Link href={href}>{content}</Link>;
  }

  return content;
}

