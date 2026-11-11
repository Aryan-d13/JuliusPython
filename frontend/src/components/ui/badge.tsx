import * as React from "react";
import { cn } from "@/lib/utils";

export interface BadgeProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?:
    | "default"
    | "red"
    | "secondary"
    | "success"
    | "warning"
    | "destructive"
    | "outline";
}

export function Badge({
  className,
  variant = "default",
  ...props
}: BadgeProps) {
  const variantStyles = {
    default: "bg-red-500/10 text-red-400 border-red-500/30",
    red: "bg-red-600/20 text-red-300 border-red-500/40 shadow-sm",
    secondary: "bg-[#171B28] text-[#94A3B8] border-[#22283C]",
    success: "bg-emerald-500/10 text-emerald-400 border-emerald-500/30",
    warning: "bg-amber-500/10 text-amber-400 border-amber-500/30",
    destructive: "bg-red-500/20 text-red-400 border-red-500/40",
    outline: "border-[#1F2639] text-[#94A3B8]",
  };

  return (
    <div
      className={cn(
        "inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium transition-colors",
        variantStyles[variant],
        className
      )}
      {...props}
    />
  );
}
