"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { Sidebar } from "@/components/layout/sidebar";
import { TopNav } from "@/components/layout/top-nav";
import { useAuth } from "@/hooks/use-auth";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const router = useRouter();
  const { user, isInitialized, checkAuth } = useAuth();
  const [sidebarOpen, setSidebarOpen] = React.useState(false);

  React.useEffect(() => {
    checkAuth();
  }, [checkAuth]);

  return (
    <div className="min-h-screen bg-[#07080B] text-[#F8FAFC] flex flex-col relative overflow-x-hidden">
      {/* Background Atmospheric Crimson Glows */}
      <div className="fixed inset-0 pointer-events-none z-0">
        <div className="absolute -top-40 right-10 h-96 w-96 rounded-full bg-red-600/10 blur-[140px]" />
        <div className="absolute top-1/3 -left-20 h-80 w-80 rounded-full bg-red-600/5 blur-[120px]" />
        <div className="absolute -bottom-20 right-1/4 h-96 w-96 rounded-full bg-red-900/10 blur-[160px]" />
      </div>

      <React.Suspense fallback={null}>
        <Sidebar
          isOpen={sidebarOpen}
          onClose={() => setSidebarOpen(false)}
        />
      </React.Suspense>

      <div className="flex-1 flex flex-col lg:pl-64 transition-all duration-200 relative z-10">
        <React.Suspense fallback={<div className="h-16 border-b border-[#1A1F2E] bg-[#0A0C14]/80 backdrop-blur-md" />}>
          <TopNav onMenuToggle={() => setSidebarOpen((prev) => !prev)} />
        </React.Suspense>
        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-[1400px] w-full mx-auto">
          <React.Suspense fallback={<div className="p-8 text-center text-sm text-[#94A3B8]">Loading page...</div>}>
            {children}
          </React.Suspense>
        </main>
      </div>
    </div>
  );
}
