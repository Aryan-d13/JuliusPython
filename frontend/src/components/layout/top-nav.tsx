"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Menu, Plus, Activity, User, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";

export function TopNav({ onMenuToggle }: { onMenuToggle: () => void }) {
  const pathname = usePathname();

  const getPageTitle = () => {
    if (pathname === "/dashboard") return "Overview Dashboard";
    if (pathname === "/projects") return "Projects & Pipeline";
    if (pathname === "/projects/new") return "Ingest Video";
    if (pathname.startsWith("/projects/")) return "Job Telemetry & Results";
    if (pathname === "/settings") return "Account Settings";
    return "Dashboard";
  };

  return (
    <header className="sticky top-0 z-30 flex h-16 w-full items-center justify-between border-b border-[#1E2638] bg-[#0A0D14]/80 px-4 sm:px-6 backdrop-blur-md">
      {/* Left: Mobile Toggle & Page Title */}
      <div className="flex items-center gap-3">
        <button
          onClick={onMenuToggle}
          className="rounded-lg p-2 text-[#94A3B8] hover:bg-[#141A28] hover:text-white lg:hidden"
        >
          <Menu className="h-5 w-5" />
          <span className="sr-only">Toggle Sidebar</span>
        </button>

        <div className="flex items-center gap-2">
          <h1 className="text-base font-semibold tracking-tight text-white">
            {getPageTitle()}
          </h1>
        </div>
      </div>

      {/* Right Actions */}
      <div className="flex items-center gap-3">
        {/* Backend Connectivity Indicator */}
        <div className="hidden sm:flex items-center gap-2 rounded-full border border-emerald-500/20 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-400">
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
            <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500" />
          </span>
          <span>Engine Online</span>
        </div>

        {/* New Video CTA */}
        {pathname !== "/projects/new" && (
          <Link href="/projects/new">
            <Button size="sm" className="gap-1.5 shadow-md shadow-indigo-500/20">
              <Plus className="h-4 w-4" />
              <span>New Video</span>
            </Button>
          </Link>
        )}

        {/* User avatar / profile button */}
        <Link href="/settings">
          <button className="flex h-9 w-9 items-center justify-center rounded-xl border border-[#1E2638] bg-[#0F131D] text-[#94A3B8] hover:border-indigo-500/40 hover:text-white transition-colors">
            <User className="h-4 w-4" />
          </button>
        </Link>
      </div>
    </header>
  );
}

