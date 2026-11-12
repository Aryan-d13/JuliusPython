"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Menu, Bell, ChevronRight } from "lucide-react";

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
        <nav aria-label="Breadcrumb" className="flex items-center gap-2 text-xs text-[#64748B]">
          {breadcrumbs.map((crumb, idx) => (
            <React.Fragment key={crumb.href}>
              {idx > 0 && <ChevronRight className="h-3 w-3 text-[#3B4254]" aria-hidden="true" />}
              <Link
                href={crumb.href}
                className={
                  idx === breadcrumbs.length - 1
                    ? "font-semibold text-white tracking-wide"
                    : "text-[#94A3B8] hover:text-white transition-colors"
                }
                aria-current={idx === breadcrumbs.length - 1 ? "page" : undefined}
              >
                {crumb.label}
              </Link>
            </React.Fragment>
          ))}
        </nav>
      </div>

      {/* Right Actions: Notification Bell */}
      <div className="flex items-center gap-3">
        {/* Notification Bell */}
        <button
          type="button"
          aria-label="Notifications"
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
