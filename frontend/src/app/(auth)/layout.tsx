import * as React from "react";
import Link from "next/link";
import { Sparkles, Video } from "lucide-react";

export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="relative min-h-screen flex flex-col justify-center items-center px-4 py-12 sm:px-6 lg:px-8 bg-[#0A0D14]">
      {/* Background ambient subtle glow */}
      <div className="absolute top-1/4 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[500px] h-[350px] bg-indigo-600/10 rounded-full blur-[120px] pointer-events-none" />

      {/* Brand Header */}
      <div className="sm:mx-auto sm:w-full sm:max-w-md text-center mb-8 relative z-10">
        <Link
          href="/"
          className="inline-flex items-center gap-2.5 text-2xl font-bold tracking-tight text-white group"
        >
          <div className="h-10 w-10 rounded-xl bg-gradient-to-tr from-indigo-600 to-violet-500 flex items-center justify-center shadow-lg shadow-indigo-500/20 group-hover:scale-105 transition-transform duration-200">
            <Video className="h-5 w-5 text-white" />
          </div>
          <span className="bg-gradient-to-r from-white via-slate-100 to-slate-400 bg-clip-text text-transparent">
            Julius
          </span>
          <span className="flex items-center text-xs font-semibold px-2 py-0.5 rounded-full bg-indigo-500/10 text-indigo-400 border border-indigo-500/20">
            <Sparkles className="h-3 w-3 mr-1" />
            AI Video
          </span>
        </Link>
        <p className="mt-2 text-sm text-[#94A3B8]">
          Autonomous short-form video generation & virality intelligence
        </p>
      </div>

      {/* Main Form Shell */}
      <div className="w-full sm:max-w-[440px] relative z-10">
        <div className="rounded-2xl border border-[#1E2638] bg-[#0F131D]/90 p-8 shadow-2xl backdrop-blur-xl">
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
