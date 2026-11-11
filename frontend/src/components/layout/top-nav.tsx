"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Menu, Bell, ChevronRight, Home } from "lucide-react";

export function TopNav({ onMenuToggle }: { onMenuToggle: () => void }) {
  const pathname = usePathname();

  const getBreadcrumbs = () => {
    if (pathname === "/create-job" || pathname === "/projects/new") {
      return [{ label: "Create Job", href: "/create-job" }];
    }
    if (pathname === "/active-jobs" || pathname === "/projects") {
      return [{ label: "Active Jobs", href: "/active-jobs" }];
    }
    if (pathname === "/history") {
      return [{ label: "Job History", href: "/history" }];
    }
    if (pathname === "/library") {
      return [{ label: "Library", href: "/library" }];
    }
    if (pathname.startsWith("/projects/")) {
      return [
        { label: "Active Jobs", href: "/active-jobs" },
        { label: "Job Details", href: pathname },
      ];
    }
    if (pathname === "/settings") {
      return [{ label: "Settings", href: "/settings" }];
    }
    return [{ label: "Dashboard", href: "/" }];
  };

  const breadcrumbs = getBreadcrumbs();

  return (
    <header className="sticky top-0 z-30 flex h-16 w-full items-center justify-between border-b border-[#161A26] bg-[#07080B]/80 px-4 sm:px-8 backdrop-blur-md">
      {/* Left: Mobile Toggle & Breadcrumbs */}
      <div className="flex items-center gap-3">
        <button
          onClick={onMenuToggle}
          className="rounded-lg p-2 text-[#94A3B8] hover:bg-[#121520] hover:text-white lg:hidden cursor-pointer"
        >
          <Menu className="h-5 w-5" />
          <span className="sr-only">Toggle Sidebar</span>
        </button>

        {/* Breadcrumb row */}
        <nav className="flex items-center gap-1.5 text-xs text-[#64748B]">
          <Link
            href="/"
            className="flex items-center text-[#94A3B8] hover:text-white transition-colors"
          >
            <Home className="h-3.5 w-3.5" />
          </Link>
          {breadcrumbs.map((crumb, idx) => (
            <React.Fragment key={crumb.href}>
              <ChevronRight className="h-3 w-3 text-[#3B4254]" />
              <Link
                href={crumb.href}
                className={
                  idx === breadcrumbs.length - 1
                    ? "font-medium text-white"
                    : "text-[#94A3B8] hover:text-white transition-colors"
                }
              >
                {crumb.label}
              </Link>
            </React.Fragment>
          ))}
        </nav>
      </div>

      {/* Right Actions: Status & Notification Bell */}
      <div className="flex items-center gap-3">
        {/* Engine status indicator */}
        <div className="hidden sm:flex items-center gap-2 rounded-full border border-emerald-500/20 bg-emerald-500/10 px-3 py-1 text-[11px] font-medium text-emerald-400">
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
            <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500" />
          </span>
          <span>Julius Engine Active</span>
        </div>

        {/* Notification Bell */}
        <button
          title="Notifications"
          className="relative rounded-xl border border-[#1C2130] bg-[#0E111A] p-2 text-[#94A3B8] hover:text-white hover:border-[#283045] transition-colors cursor-pointer"
        >
          <Bell className="h-4 w-4" />
          {/* Notification Ping Badge */}
          <span className="absolute top-1.5 right-1.5 h-2 w-2 rounded-full bg-red-500 ring-2 ring-[#07080B]" />
        </button>
      </div>
    </header>
  );
}
