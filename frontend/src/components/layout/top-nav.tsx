"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Menu, Bell, ChevronRight, Wifi, WifiOff, Settings as SettingsIcon, X, CheckCircle2 } from "lucide-react";
import { useServerHealth } from "@/hooks/use-server-health";
import { getApiBaseUrl, setCustomApiUrl } from "@/lib/api/client";

export function TopNav({ onMenuToggle }: { onMenuToggle: () => void }) {
  const pathname = usePathname();
  const { isOnline, status, checkHealth } = useServerHealth(10000);
  const [isConfigOpen, setIsConfigOpen] = React.useState(false);
  const [customUrlInput, setCustomUrlInput] = React.useState("");

  const handleOpenConfig = () => {
    setCustomUrlInput(getApiBaseUrl());
    setIsConfigOpen(true);
  };

  const handleSaveConfig = () => {
    setCustomApiUrl(customUrlInput);
    setIsConfigOpen(false);
    checkHealth();
  };

  const handleResetConfig = () => {
    setCustomApiUrl("");
    setCustomUrlInput(process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000");
    setIsConfigOpen(false);
    checkHealth();
  };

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

      {/* Right Actions: Server Status & Notification Bell */}
      <div className="flex items-center gap-3">
        {/* Server Online / Offline Status Badge (Clickable to inspect / change backend URL) */}
        {status === "checking" ? (
          <button
            onClick={handleOpenConfig}
            className="flex items-center gap-1.5 rounded-full border border-[#1E2433] bg-[#0E111A] px-2.5 py-1 text-[11px] font-medium text-[#64748B] hover:border-[#2D3748] cursor-pointer transition-colors"
          >
            <span className="h-1.5 w-1.5 rounded-full bg-[#64748B] animate-pulse" />
            <span className="hidden sm:inline">Checking Engine...</span>
          </button>
        ) : isOnline ? (
          <button
            onClick={handleOpenConfig}
            title="Local Julius backend is connected. Click to view or change backend tunnel."
            className="flex items-center gap-1.5 rounded-full border border-emerald-500/20 bg-emerald-500/10 px-2.5 py-1 text-[11px] font-semibold text-emerald-400 tracking-wide hover:bg-emerald-500/20 hover:border-emerald-500/40 cursor-pointer transition-all"
          >
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 shadow-[0_0_6px_#34d399]" />
            <span>SERVER ONLINE</span>
          </button>
        ) : (
          <button
            onClick={handleOpenConfig}
            title="Local backend is unreachable. Click to paste your current tunnel URL or reconnect."
            className="flex items-center gap-1.5 rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 text-[11px] font-semibold text-amber-400 tracking-wide hover:bg-amber-500/20 hover:border-amber-500/50 cursor-pointer transition-all animate-pulse"
          >
            <span className="h-1.5 w-1.5 rounded-full bg-amber-400" />
            <span>SERVER OFFLINE</span>
            <SettingsIcon className="h-3 w-3 ml-0.5 opacity-70" />
          </button>
        )}

        {/* Notification Bell */}
        <button
          type="button"
          aria-label="Notifications"
          title="Notifications"
          className="relative rounded-xl border border-[#1C2130] bg-[#0E111A] p-2 text-[#94A3B8] hover:text-white hover:border-[#283045] transition-colors cursor-pointer"
        >
          <Bell className="h-4 w-4" />
          <span className="absolute top-1.5 right-1.5 h-2 w-2 rounded-full bg-red-500 ring-2 ring-[#07080B]" />
        </button>
      </div>

      {/* Backend Tunnel Connection Modal */}
      {isConfigOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-4">
          <div className="w-full max-w-md rounded-2xl border border-[#23293D] bg-[#0E111A] p-6 shadow-2xl shadow-black/80">
            <div className="flex items-center justify-between pb-3 border-b border-[#1E2436]">
              <div className="flex items-center gap-2">
                <div className="h-8 w-8 rounded-lg bg-red-500/10 border border-red-500/20 flex items-center justify-center text-red-400">
                  <Wifi className="h-4 w-4" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-white">Engine Connection</h3>
                  <p className="text-[11px] text-[#94A3B8]">Configure your local Julius backend</p>
                </div>
              </div>
              <button
                onClick={() => setIsConfigOpen(false)}
                className="rounded-lg p-1 text-[#94A3B8] hover:text-white hover:bg-[#1A1F2E] transition-colors"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-4 space-y-4">
              <div>
                <label className="block text-xs font-medium text-[#CBD5E1] mb-1.5">
                  Backend API URL
                </label>
                <input
                  type="url"
                  value={customUrlInput}
                  onChange={(e) => setCustomUrlInput(e.target.value)}
                  placeholder="https://your-tunnel.trycloudflare.com"
                  className="w-full rounded-xl border border-[#23293D] bg-[#07080B] px-3.5 py-2.5 text-xs text-white placeholder-[#64748B] focus:border-red-500 focus:outline-none transition-colors"
                />
                <p className="mt-1.5 text-[10px] text-[#64748B] leading-relaxed">
                  When you run <code className="text-red-400 bg-red-500/10 px-1 py-0.5 rounded">start_julius_vercel_tunnel.bat</code>, paste the active Tunnel URL here if it changed.
                </p>
              </div>

              <div className="flex items-center justify-between pt-2">
                <button
                  type="button"
                  onClick={handleResetConfig}
                  className="text-xs text-[#94A3B8] hover:text-white underline cursor-pointer"
                >
                  Reset to Default
                </button>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setIsConfigOpen(false)}
                    className="rounded-xl border border-[#23293D] bg-[#141824] px-4 py-2 text-xs font-medium text-[#94A3B8] hover:text-white transition-colors cursor-pointer"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    onClick={handleSaveConfig}
                    className="rounded-xl bg-red-600 px-4 py-2 text-xs font-bold text-white shadow-lg shadow-red-950/50 hover:bg-red-500 transition-colors cursor-pointer"
                  >
                    Save & Connect
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </header>
  );
}
