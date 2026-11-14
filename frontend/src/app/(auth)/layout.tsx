import * as React from "react";
import Link from "next/link";
import { Logo } from "@/components/layout/logo";

export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="relative min-h-screen flex flex-col justify-center items-center px-4 py-12 sm:px-6 lg:px-8 bg-[#07080B] text-[#F8FAFC]">
      {/* Background ambient red glow */}
      <div className="absolute top-1/4 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[550px] h-[400px] bg-red-600/10 rounded-full blur-[140px] pointer-events-none" />

      {/* Brand Header */}
      <div className="sm:mx-auto sm:w-full sm:max-w-md text-center mb-8 relative z-10 flex flex-col items-center">
        <Logo size="lg" href="/" />
        <p className="mt-3 text-xs text-[#94A3B8]">
          Autonomous short-form video generation & virality intelligence
        </p>
      </div>

      {/* Main Form Shell */}
      <div className="w-full sm:max-w-[440px] relative z-10">
        <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A]/95 p-8 shadow-2xl shadow-red-950/40 backdrop-blur-xl">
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
