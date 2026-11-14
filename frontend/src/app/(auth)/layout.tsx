import * as React from "react";
import Link from "next/link";
import { Logo } from "@/components/layout/logo";

export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="relative min-h-screen flex flex-col justify-center items-center px-4 py-12 sm:px-6 lg:px-8 bg-[#050608] text-[#F8FAFC]">
      {/* Background ambient crimson glow matching JuliusLogo */}
      <div className="absolute top-1/4 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[700px] h-[500px] bg-gradient-to-b from-red-600/20 via-red-900/10 to-transparent rounded-full blur-[160px] pointer-events-none" />

      {/* Brand Header */}
      <div className="sm:mx-auto sm:w-full sm:max-w-md text-center mb-8 relative z-10 flex flex-col items-center">
        <Logo size="lg" href="/" />
        <p className="mt-3 text-xs text-[#94A3B8] font-medium tracking-wide">
          Autonomous short-form video generation & virality intelligence
        </p>
      </div>

      {/* Main Form Shell */}
      <div className="w-full sm:max-w-[440px] relative z-10">
        <div className="rounded-2xl border border-red-500/20 bg-[#0A0C14]/95 p-8 shadow-2xl shadow-red-950/50 backdrop-blur-xl">
          {children}
        </div>
      </div>

      {/* Subtle Footer */}
      <div className="mt-8 text-center text-xs text-[#64748B] relative z-10">
        &copy; 2026 Julius AI Platform. All rights reserved.
      </div>
    </div>
  );
}
