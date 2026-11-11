import * as React from "react";
import { Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "default" | "secondary" | "outline" | "ghost" | "destructive" | "subtle" | "red";
  size?: "default" | "sm" | "lg" | "icon" | "pill";
  isLoading?: boolean;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      className,
      variant = "default",
      size = "default",
      isLoading = false,
      disabled,
      children,
      ...props
    },
    ref
  ) => {
    const baseStyles =
      "inline-flex items-center justify-center whitespace-nowrap rounded-xl text-sm font-medium transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-500/50 disabled:pointer-events-none disabled:opacity-50 select-none cursor-pointer";

    const variantStyles = {
      default:
        "bg-gradient-to-r from-red-600 to-red-700 text-white shadow-md hover:from-red-500 hover:to-red-600 active:from-red-700 active:to-red-800 shadow-red-950/40 border border-red-500/40 font-semibold",
      red:
        "bg-red-600 text-white hover:bg-red-500 active:bg-red-700 shadow-lg shadow-red-950/50 border border-red-500/50 font-semibold",
      secondary:
        "bg-[#121520] text-[#F8FAFC] border border-[#202638] hover:bg-[#181D2C] hover:border-red-500/30",
      outline:
        "border border-[#202638] bg-transparent text-[#F8FAFC] hover:bg-[#121520] hover:border-red-500/40",
      ghost:
        "bg-transparent text-[#94A3B8] hover:text-[#F8FAFC] hover:bg-[#141824]",
      destructive:
        "bg-red-700 text-white hover:bg-red-600 focus-visible:ring-red-500 shadow-sm",
      subtle:
        "bg-red-500/10 text-red-400 border border-red-500/20 hover:bg-red-500/20",
    };

    const sizeStyles = {
      default: "h-10 px-4 py-2",
      sm: "h-8 rounded-lg px-3 text-xs",
      lg: "h-12 rounded-xl px-6 text-base font-semibold",
      pill: "h-10 rounded-full px-5 text-sm font-semibold",
      icon: "h-9 w-9 rounded-lg p-0",
    };

    return (
      <button
        ref={ref}
        disabled={disabled || isLoading}
        className={cn(baseStyles, variantStyles[variant], sizeStyles[size], className)}
        {...props}
      >
        {isLoading && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
        {children}
      </button>
    );
  }
);
Button.displayName = "Button";
