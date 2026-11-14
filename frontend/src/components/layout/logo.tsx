"use client";

import React from "react";
import Link from "next/link";
import { cn } from "@/lib/utils";

interface LogoProps {
  className?: string;
  size?: "sm" | "default" | "lg" | "xl";
  href?: string;
  showBeta?: boolean;
  showAi?: boolean;
}

export function Logo({
  className,
  size = "default",
  href = "/",
  showBeta = true,
  showAi = true,
}: LogoProps) {
  const iconSizes = {
    sm: "h-6 w-6",
    default: "h-8 w-8",
    lg: "h-11 w-11",
    xl: "h-16 w-16",
  };

  const textSizes = {
    sm: "text-sm tracking-[0.16em]",
    default: "text-lg tracking-[0.18em]",
    lg: "text-2xl tracking-[0.20em]",
    xl: "text-3xl tracking-[0.22em]",
  };

  const aiBadgeSizes = {
    sm: "text-[9px] px-1 py-0.5",
    default: "text-[10px] px-1.5 py-0.5",
    lg: "text-xs px-2 py-0.5",
    xl: "text-sm px-2.5 py-1",
  };

  const betaBadgeSizes = {
    sm: "text-[9px] px-1.5 py-0.5",
    default: "text-[10px] px-2 py-0.5",
    lg: "text-xs px-2.5 py-0.5",
    xl: "text-sm px-3 py-1",
  };

  const content = (
    <div
      className={cn(
        "inline-flex items-center gap-2.5 select-none group cursor-pointer transition-transform duration-200 active:scale-98",
        className
      )}
    >
      {/* 3D Cinematic Filmstrip "J" Emblem from JuliusLogo */}
      <div
        className={cn(
          "relative flex items-center justify-center shrink-0 rounded-lg overflow-hidden bg-black/60 border border-red-500/20 shadow-md shadow-red-950/40",
          iconSizes[size]
        )}
      >
        {/* Ambient back-glow on hover */}
        <div className="absolute inset-0 bg-red-600/40 rounded-full blur-md opacity-0 group-hover:opacity-100 transition-opacity duration-300 pointer-events-none" />
        <img
          src="/julius-emblem-square.png"
          alt="Julius 3D Film Mark"
          className="w-full h-full object-contain relative z-10 drop-shadow-[0_0_10px_rgba(239,68,68,0.6)] group-hover:drop-shadow-[0_0_16px_rgba(239,68,68,0.9)] group-hover:scale-105 transition-all duration-300"
        />
      </div>

      {/* Brand Logotype + Badges */}
      <div className="flex items-center gap-2">
        <span
          className={cn(
            "font-black uppercase text-white font-sans drop-shadow-[0_1px_4px_rgba(0,0,0,0.8)]",
            textSizes[size]
          )}
        >
          Julius
        </span>

        {/* AI Pill Badge matching the logo */}
        {showAi && (
          <span
            className={cn(
              "font-mono font-bold tracking-wider rounded border border-red-500/40 bg-red-500/10 text-red-400 uppercase",
              aiBadgeSizes[size]
            )}
          >
            AI
          </span>
        )}

        {/* Beta Badge */}
        {showBeta && (
          <span
            className={cn(
              "font-semibold rounded-full border border-red-500/30 bg-gradient-to-r from-red-500/15 to-red-600/10 text-red-300 shadow-sm",
              betaBadgeSizes[size]
            )}
          >
            Beta
          </span>
        )}
      </div>
    </div>
  );

  if (href) {
    return <Link href={href}>{content}</Link>;
  }

  return content;
}
