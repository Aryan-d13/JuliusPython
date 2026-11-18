"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Home,
  Plus,
  Activity,
  Clock,
  Layers,
  Settings,
  LogOut,
  ChevronDown,
  Coins,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { Logo } from "@/components/layout/logo";
import { useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/hooks/use-auth";
import { useJobs } from "@/hooks/use-jobs";
import { useCreditBalance } from "@/hooks/use-credits";
import { CreditStoreModal } from "@/components/billing/credit-store-modal";

export function Sidebar({
  isOpen,
  onClose,
}: {
  isOpen?: boolean;
  onClose?: () => void;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const queryClient = useQueryClient();
  const { user, signOut } = useAuth();
  const { data: jobList } = useJobs({ limit: 50 });
  const { data: creditBalance } = useCreditBalance();

  const [userMenuOpen, setUserMenuOpen] = React.useState(false);
  const [storeModalOpen, setStoreModalOpen] = React.useState(false);

  // Compute live active jobs count for the badge (excluding terminal and stale abandoned jobs)
  const activeJobsCount = React.useMemo(() => {
    const now = Date.now();
    const items = jobList?.items || jobList?.jobs || [];
    return items.filter((j) => {
      if (["COMPLETED", "FAILED", "CANCELLED"].includes(j.status)) return false;
      const lastTime = new Date(j.updated_at || j.created_at).getTime();
      if (!isNaN(lastTime) && now - lastTime > 120 * 60 * 1000) return false;
      return true;
    }).length;
  }, [jobList]);

  const handleSignOut = async () => {
    await signOut();
    router.push("/signin");
  };

  const navLinks = [
    {
      title: "Home",
      href: "/dashboard",
      icon: Home,
      exact: true,
    },
    {
      title: "Active Jobs",
      href: "/active-jobs",
      icon: Activity,
      badge: activeJobsCount > 0 ? activeJobsCount : undefined,
    },
    {
      title: "Job History",
      href: "/history",
      icon: Clock,
    },
    {
      title: "Library",
      href: "/library",
      icon: Layers,
    },
  ];

  const isCreateJobActive =
    pathname === "/create-job" || pathname === "/projects/new";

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
          "fixed top-0 bottom-0 left-0 z-40 flex w-64 flex-col border-r border-[#191D2B] bg-[#0A0C13] transition-transform duration-200 lg:translate-x-0 select-none",
          isOpen ? "translate-x-0" : "-translate-x-full"
        )}
      >
        {/* Brand Header with Red Play Icon + Beta Badge */}
        <div className="flex h-18 items-center px-6 border-b border-[#161A26]">
          <Logo size="default" href="/dashboard" />
        </div>

        {/* Primary Action Button: "+ Create Job" */}
        <div className="px-4 pt-5 pb-3">
          <Link
            href="/create-job"
            className={cn(
              "flex items-center gap-2.5 w-full rounded-xl px-4 py-3 text-sm font-semibold transition-all duration-200 shadow-md",
              isCreateJobActive
                ? "bg-gradient-to-r from-red-600 to-red-700 text-white shadow-red-950/60 border border-red-500/50 shadow-lg"
                : "border border-red-500/30 bg-red-500/10 text-red-400 hover:bg-red-500/20 hover:border-red-500/50"
            )}
          >
            <Plus className="h-4 w-4 shrink-0 stroke-[2.5]" />
            <span>Create Job</span>
          </Link>
        </div>

        {/* Navigation Links */}
        <div className="flex-1 overflow-y-auto px-4 py-2 space-y-1.5">
          {navLinks.map((item) => {
            const isActive = item.exact
              ? pathname === item.href
              : pathname === item.href || pathname.startsWith(`${item.href}/`);

            const Icon = item.icon;

            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex items-center justify-between rounded-xl px-3.5 py-2.5 text-sm font-medium transition-all duration-150 group",
                  isActive
                    ? "bg-[#141824] text-white border border-[#232A3E]"
                    : "text-[#94A3B8] hover:text-white hover:bg-[#121520]"
                )}
              >
                <div className="flex items-center gap-3">
                  <Icon
                    className={cn(
                      "h-4 w-4 transition-colors",
                      isActive
                        ? "text-red-400"
                        : "text-[#64748B] group-hover:text-red-400"
                    )}
                  />
                  <span>{item.title}</span>
                </div>

                {item.badge !== undefined && (
                  <span
                    className={cn(
                      "flex h-5 min-w-[20px] items-center justify-center rounded-full px-1.5 text-[10px] font-bold",
                      isActive
                        ? "bg-red-600 text-white shadow-sm"
                        : "bg-red-500/20 text-red-400 border border-red-500/30"
                    )}
                  >
                    {item.badge}
                  </span>
                )}
              </Link>
            );
          })}
        </div>

        {/* Credit Balance Card */}
        <div className="px-4 pb-2">
          <div className="flex items-center justify-between p-2.5 rounded-xl bg-gradient-to-r from-[#141824] to-[#10131E] border border-[#232A3E]">
            <div className="flex items-center gap-2">
              <div className="h-7 w-7 rounded-lg bg-amber-500/10 border border-amber-500/20 flex items-center justify-center text-amber-400">
                <Coins className="h-3.5 w-3.5" />
              </div>
              <div>
                <p className="text-[10px] uppercase font-bold text-[#64748B] tracking-wider leading-none">Credits</p>
                <p className="text-xs font-extrabold text-white leading-tight mt-0.5">
                  {creditBalance?.available_balance ?? 0}
                </p>
              </div>
            </div>
            <button
              onClick={() => setStoreModalOpen(true)}
              className="px-2.5 py-1 text-[11px] font-bold rounded-lg bg-red-600 hover:bg-red-500 text-white transition-colors cursor-pointer shadow-sm"
            >
              + Buy
            </button>
          </div>
        </div>

        {/* Sidebar Footer: User Profile */}
        <div className="p-4 border-t border-[#161A26]">
          {/* User Profile Card */}
          <div className="relative">
            <div
              onClick={() => setUserMenuOpen((prev) => !prev)}
              className="flex items-center justify-between rounded-xl border border-[#1C2130] bg-[#0E111A] p-2 cursor-pointer hover:border-[#283045] transition-colors"
            >
              <div className="flex items-center gap-2.5 min-w-0">
                {user?.avatar_url ? (
                  <img
                    src={user.avatar_url}
                    alt=""
                    className="h-8 w-8 rounded-lg object-cover shrink-0 border border-[#232A3E]"
                  />
                ) : (
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-gradient-to-tr from-red-600 to-red-800 text-xs font-bold text-white shadow-sm">
                    {user?.full_name ? user.full_name[0].toUpperCase() : (user?.email ? user.email[0].toUpperCase() : "U")}
                  </div>
                )}
                <div className="truncate">
                  <p className="text-xs font-semibold text-white truncate">
                    {user?.full_name || user?.email || "User"}
                  </p>
                  <p className="text-[10px] text-[#64748B] truncate">
                    {user?.email || "Google Account"}
                  </p>
                </div>
              </div>
              <ChevronDown
                className={cn(
                  "h-4 w-4 text-[#64748B] transition-transform duration-200 shrink-0 mr-1",
                  userMenuOpen && "rotate-180 text-white"
                )}
              />
            </div>

            {/* Dropdown Menu */}
            {userMenuOpen && (
              <div className="absolute bottom-full left-0 right-0 mb-2 rounded-xl border border-[#232A3E] bg-[#10131E] p-1.5 shadow-xl z-50 space-y-1">
                <Link
                  href="/settings"
                  onClick={() => setUserMenuOpen(false)}
                  className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-[#94A3B8] hover:text-white hover:bg-[#181D2C] transition-colors"
                >
                  <Settings className="h-3.5 w-3.5" />
                  Account Settings
                </Link>
                <button
                  onClick={async () => {
                    queryClient.clear();
                    await signOut();
                    router.push("/");
                  }}
                  className="w-full flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-red-400 hover:text-red-300 hover:bg-red-500/10 transition-colors cursor-pointer"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  Sign Out
                </button>
              </div>
            )}
          </div>
        </div>
      </aside>

      <CreditStoreModal
        open={storeModalOpen}
        onOpenChange={setStoreModalOpen}
      />
    </>
  );
}
