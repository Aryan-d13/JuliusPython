"use client";

import React, { useState } from "react";
import {
  Coins,
  Check,
  Sparkles,
  ShieldCheck,
  CreditCard,
  QrCode,
  Loader2,
} from "lucide-react";
import { Dialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { useCreditBalance, useCreditPackages, useCreateCheckout } from "@/hooks/use-credits";
import { cn } from "@/lib/utils";

interface CreditStoreModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function CreditStoreModal({ open, onOpenChange }: CreditStoreModalProps) {
  const { data: balance } = useCreditBalance();
  const { data: packages, isLoading } = useCreditPackages();
  const checkoutMutation = useCreateCheckout();

  const [selectedPackageId, setSelectedPackageId] = useState<string>("creator_500");

  const handleCheckout = () => {
    if (!selectedPackageId) return;
    checkoutMutation.mutate(
      {
        package_id: selectedPackageId,
        provider: "razorpay",
      },
      {
        onSuccess: (data) => {
          if (data.provider === "razorpay") {
            onOpenChange(false);
          }
        },
      }
    );
  };

  const selectedPkg = packages?.find((p) => p.id === selectedPackageId);

  return (
    <Dialog open={open} onOpenChange={onOpenChange} className="max-w-3xl">
      <div className="space-y-6">
        {/* Header */}
        <div className="text-center space-y-1.5 pt-1">
          <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-red-500/10 border border-red-500/20 text-red-400 text-xs font-semibold mb-1">
            <Coins className="h-3.5 w-3.5" />
            <span>Prepaid Video Credits</span>
          </div>
          <h2 className="text-2xl font-black text-white tracking-tight sm:text-3xl">
            Choose Your <span className="text-red-500">Credit Pack</span>
          </h2>
          <p className="text-xs sm:text-sm text-[#94A3B8] max-w-md mx-auto">
            10 credits = 1 fully rendered viral 9:16 reel with dynamic subtitles and AI hooks.
          </p>
        </div>

        {/* Current Balance & Accepted Methods Bar */}
        <div className="flex flex-wrap items-center justify-between gap-3 p-3.5 rounded-xl bg-[#141824] border border-[#232A3E]">
          {/* Current Balance */}
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-lg bg-amber-500/10 border border-amber-500/20 flex items-center justify-center text-amber-400">
              <Coins className="h-4.5 w-4.5" />
            </div>
            <div>
              <p className="text-[10px] uppercase font-bold text-[#64748B] tracking-wider">Your Balance</p>
              <p className="text-sm font-bold text-white">
                {balance?.available_balance ?? 0} <span className="text-xs text-[#94A3B8]">credits</span>
              </p>
            </div>
          </div>

          {/* Payment Methods */}
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-[#0A0C13] border border-[#232A3E] text-xs text-[#94A3B8]">
            <div className="flex items-center gap-1.5 text-emerald-400 font-medium">
              <QrCode className="h-3.5 w-3.5" />
              <span>UPI / QR</span>
            </div>
            <span className="text-[#334155]">•</span>
            <div className="flex items-center gap-1.5 text-white font-medium">
              <CreditCard className="h-3.5 w-3.5 text-blue-400" />
              <span>Cards & NetBanking</span>
            </div>
          </div>
        </div>

        {/* Package Grid (Pure INR Pricing) */}
        {isLoading ? (
          <div className="flex items-center justify-center py-12">
            <Loader2 className="h-8 w-8 animate-spin text-red-500" />
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {(packages || []).map((pkg) => {
              const isSelected = selectedPackageId === pkg.id;
              const clipsCount = Math.floor(pkg.credits / 10);
              const perClipInr = Math.round(pkg.price_inr_paise / 100 / clipsCount);

              return (
                <div
                  key={pkg.id}
                  onClick={() => setSelectedPackageId(pkg.id)}
                  className={cn(
                    "relative flex flex-col justify-between p-4 rounded-xl border transition-all cursor-pointer select-none",
                    isSelected
                      ? "bg-gradient-to-b from-[#181D2C] to-[#111420] border-red-500 shadow-xl shadow-red-950/40 ring-1 ring-red-500"
                      : "bg-[#101420] border-[#1E2536] hover:border-[#2D374D] hover:bg-[#131826]"
                  )}
                >
                  {/* Badge */}
                  {pkg.badge && (
                    <div className="absolute -top-2.5 right-3 px-2 py-0.5 rounded-full text-[10px] font-extrabold uppercase tracking-wider bg-gradient-to-r from-red-600 to-amber-600 text-white shadow-md">
                      {pkg.badge}
                    </div>
                  )}

                  <div className="space-y-3">
                    <div>
                      <h3 className="text-sm font-bold text-white">{pkg.name}</h3>
                      <p className="text-xs text-[#94A3B8]">{clipsCount} vertical reels</p>
                    </div>

                    <div className="space-y-1">
                      <div className="flex items-baseline gap-1">
                        <span className="text-2xl font-black text-white">{pkg.price_inr_formatted}</span>
                      </div>
                      <p className="text-[11px] text-emerald-400 font-medium">
                        ₹{perClipInr} / clip
                      </p>
                    </div>

                    <div className="pt-2 border-t border-[#1C2333] space-y-1.5 text-xs text-[#94A3B8]">
                      <div className="flex items-center gap-1.5">
                        <Check className="h-3.5 w-3.5 text-red-500 shrink-0" />
                        <span><strong className="text-white">{pkg.credits}</strong> video credits</span>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <Check className="h-3.5 w-3.5 text-red-500 shrink-0" />
                        <span>Up to <strong className="text-white">{clipsCount}</strong> viral reels</span>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <Check className="h-3.5 w-3.5 text-red-500 shrink-0" />
                        <span>Auto dynamic subtitles</span>
                      </div>
                    </div>
                  </div>

                  <div className="pt-4">
                    <div
                      className={cn(
                        "w-full py-2 rounded-lg text-xs font-bold text-center transition-all",
                        isSelected
                          ? "bg-red-600 text-white shadow-md"
                          : "bg-[#1A2234] text-[#94A3B8] hover:text-white"
                      )}
                    >
                      {isSelected ? "Selected" : "Select"}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {/* Footer with Razorpay info and Checkout button */}
        <div className="flex flex-col sm:flex-row items-center justify-between gap-4 pt-4 border-t border-[#1C2333]">
          <div className="flex items-center gap-2 text-xs text-[#94A3B8]">
            <ShieldCheck className="h-4 w-4 text-emerald-400 shrink-0" />
            <span>256-bit encrypted checkout • UPI, Cards & NetBanking via Razorpay</span>
          </div>

          <div className="flex items-center gap-3 w-full sm:w-auto">
            <Button
              variant="outline"
              size="sm"
              onClick={() => onOpenChange(false)}
              className="w-full sm:w-auto"
            >
              Cancel
            </Button>
            <Button
              size="sm"
              disabled={checkoutMutation.isPending || !selectedPackageId}
              onClick={handleCheckout}
              className="w-full sm:w-auto bg-gradient-to-r from-red-600 to-red-700 hover:from-red-500 hover:to-red-600 text-white font-bold shadow-lg shadow-red-950/50"
            >
              {checkoutMutation.isPending ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>Opening Razorpay...</span>
                </>
              ) : (
                <>
                  <Sparkles className="h-4 w-4" />
                  <span>
                    Pay {selectedPkg?.price_inr_formatted ? `${selectedPkg.price_inr_formatted}` : ""} via Razorpay
                  </span>
                </>
              )}
            </Button>
          </div>
        </div>
      </div>
    </Dialog>
  );
}
