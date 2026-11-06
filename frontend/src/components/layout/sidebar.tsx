"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  LayoutDashboard,
  Film,
  PlusCircle,
  Settings,
  LogOut,
  Sparkles,
  Video,
  ChevronRight,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useAuth } from "@/hooks/use-auth";

const navItems = [
  {
    title: "Overview",
    href: "/dashboard",
    icon: LayoutDashboard,
  },
  {
    title: "All Projects",
    href: "/projects",
    icon: Film,
  },
  {
    title: "New Video",
    href: "/projects/new",
    icon: PlusCircle,
  },
  {
    title: "Settings",
    href: "/settings",
    icon: Settings,
  },
];

export function Sidebar({
  isOpen,
  onClose,
}: {
  isOpen?: boolean;
  onClose?: () => void;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, signOut } = useAuth();

  const handleSignOut = async () => {
    await signOut();
    router.push("/signin");
  };

  return (
    <>
      {/* Mobile backdrop */}
      {isOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/80 backdrop-blur-sm lg:hidden"
          onClick={onClose}
        />
      )}

      <aside
        className={cn(
          "fixed top-0 bottom-0 left-0 z-40 flex w-64 flex-col border-r border-[#1E2638] bg-[#0A0D14] transition-transform duration-200 lg:translate-x-0",
          isOpen ? "translate-x-0" : "-translate-x-full"
        )}
      >
        {/* Brand Header */}
        <div className="flex h-16 items-center justify-between px-6 border-b border-[#1E2638]">
          <Link href="/dashboard" className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-gradient-to-tr from-indigo-600 to-violet-500 flex items-center justify-center shadow-md shadow-indigo-500/20">
              <Video className="h-4 w-4 text-white" />
            </div>
            <div className="flex flex-col">
              <span className="font-bold text-sm tracking-tight text-white flex items-center gap-1.5">
                Julius
                <span className="text-[10px] font-semibold px-1.5 py-0.2 rounded bg-indigo-500/20 text-indigo-400">
                  AI
                </span>
              </span>
              <span className="text-[10px] text-[#64748B]">Video Engine</span>
            </div>
          </Link>
        </div>

        {/* Navigation Links */}
        <div className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          <p className="px-3 text-[10px] font-semibold uppercase tracking-wider text-[#64748B] mb-2">
            Navigation
          </p>
          {navItems.map((item) => {
            const isActive =
              pathname === item.href ||
              (item.href !== "/dashboard" && pathname.startsWith(item.href));
            const Icon = item.icon;

            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={onClose}
                className={cn(
                  "group flex items-center justify-between rounded-xl px-3 py-2.5 text-xs font-medium transition-all duration-150",
                  isActive
                    ? "bg-indigo-600/10 text-indigo-400 font-semibold border border-indigo-500/20"
                    : "text-[#94A3B8] hover:bg-[#141A28] hover:text-[#F8FAFC]"
                )}
              >
                <div className="flex items-center gap-3">
                  <Icon
                    className={cn(
                      "h-4 w-4 transition-colors",
                      isActive ? "text-indigo-400" : "text-[#64748B] group-hover:text-white"
                    )}
                  />
                  <span>{item.title}</span>
                </div>
                {isActive && <ChevronRight className="h-3 w-3 text-indigo-400/70" />}
              </Link>
            );
          })}
        </div>

        {/* Pro / Engine Status Banner */}
        <div className="p-3">
          <div className="rounded-xl border border-indigo-500/20 bg-gradient-to-b from-indigo-500/10 to-transparent p-3.5">
            <div className="flex items-center gap-2 text-xs font-semibold text-indigo-300">
              <Sparkles className="h-3.5 w-3.5 text-indigo-400" />
              <span>Whisper Turbo + Gemini</span>
            </div>
            <p className="mt-1 text-[11px] text-[#94A3B8] leading-relaxed">
              GPU acceleration & word-level karaoke sync active.
            </p>
          </div>
        </div>

        {/* User Profile / Logout */}
        <div className="border-t border-[#1E2638] p-3">
          <div className="flex items-center justify-between rounded-xl p-2 bg-[#0F131D] border border-[#1E2638]">
            <div className="flex items-center gap-2.5 overflow-hidden">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-600/20 text-indigo-400 font-bold text-xs border border-indigo-500/30">
                {user?.email?.charAt(0).toUpperCase() || "U"}
              </div>
              <div className="truncate">
                <p className="text-xs font-semibold text-white truncate">
                  {user?.full_name || user?.email?.split("@")[0] || "Creator"}
                </p>
                <p className="text-[10px] text-[#64748B] truncate">{user?.email}</p>
              </div>
            </div>
            <button
              onClick={handleSignOut}
              title="Sign Out"
              className="rounded-lg p-1.5 text-[#64748B] transition-colors hover:bg-[#1E2638] hover:text-red-400"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      </aside>
    </>
  );
}

