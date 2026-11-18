"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CreateCheckoutPayload,
  CreditBalance,
  CreditEstimate,
  CreditPackage,
  creditsApi,
  LedgerHistoryResponse,
} from "@/lib/api/credits";
import { toast } from "@/stores/use-toast";

export function useCreditBalance() {
  return useQuery<CreditBalance>({
    queryKey: ["credit-balance"],
    queryFn: () => creditsApi.getBalance(),
    staleTime: 15 * 1000,
    refetchInterval: 30 * 1000,
  });
}

export function useCreditPackages() {
  return useQuery<CreditPackage[]>({
    queryKey: ["credit-packages"],
    queryFn: () => creditsApi.getPackages(),
    staleTime: 60 * 1000,
  });
}

export function useCreditEstimate(targetClipCount: number) {
  return useQuery<CreditEstimate>({
    queryKey: ["credit-estimate", targetClipCount],
    queryFn: () => creditsApi.getEstimate(targetClipCount),
    enabled: targetClipCount > 0,
  });
}

export function useCreditTransactions(limit = 50, offset = 0) {
  return useQuery<LedgerHistoryResponse>({
    queryKey: ["credit-transactions", limit, offset],
    queryFn: () => creditsApi.getTransactions(limit, offset),
    staleTime: 15 * 1000,
  });
}

function loadScript(src: string): Promise<boolean> {
  return new Promise((resolve) => {
    if (typeof window === "undefined") {
      resolve(false);
      return;
    }
    if (document.querySelector(`script[src="${src}"]`)) {
      resolve(true);
      return;
    }
    const script = document.createElement("script");
    script.src = src;
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);
    document.body.appendChild(script);
  });
}

export function useCreateCheckout() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (payload: CreateCheckoutPayload) => creditsApi.createCheckout(payload),
    onSuccess: async (data) => {
      queryClient.invalidateQueries({ queryKey: ["credit-balance"] });
      queryClient.invalidateQueries({ queryKey: ["credit-transactions"] });

      // Handle Razorpay Modal Checkout
      if (data.provider === "razorpay" && data.client_token && data.order_id) {
        const loaded = await loadScript("https://checkout.razorpay.com/v1/checkout.js");
        if (!loaded) {
          toast.error("Payment Gateway Error", "Failed to load Razorpay Checkout script");
          return;
        }

        const options = {
          key: data.client_token,
          amount: data.amount,
          currency: data.currency || "INR",
          name: "Julius AI",
          description: `${data.credits} Video Credits`,
          order_id: data.order_id,
          modal: {
            ondismiss: function () {
              toast.info("Payment Cancelled", "Checkout was closed without completing payment.");
            },
          },
          handler: async function (response: any) {
            try {
              toast.info("Verifying Payment...", "Confirming cryptographic signature with bank");
              const verifyRes = await creditsApi.verifyRazorpayPayment({
                razorpay_order_id: response.razorpay_order_id,
                razorpay_payment_id: response.razorpay_payment_id,
                razorpay_signature: response.razorpay_signature,
              });
              toast.success(
                "Payment Successful!",
                `Successfully added ${verifyRes.credits_awarded} credits! Your balance is now ${verifyRes.available_balance}.`
              );
              queryClient.invalidateQueries({ queryKey: ["credit-balance"] });
              queryClient.invalidateQueries({ queryKey: ["credit-transactions"] });
            } catch (err: any) {
              const errMsg = err.response?.data?.error?.message || err.message || "Failed to verify signature";
              toast.error("Signature Verification Failed", errMsg);
            }
          },
          theme: {
            color: "#dc2626",
          },
        };

        const rzp = new (window as any).Razorpay(options);
        rzp.on("payment.failed", function (response: any) {
          toast.error("Payment Failed", response.error?.description || "Transaction failed");
        });
        rzp.open();
        return;
      }

      if (data.checkout_url) {
        toast.info("Redirecting to checkout...", "Opening secure payment window");
        window.location.href = data.checkout_url;
      } else {
        toast.success(
          "Payment Successful (Sandbox)",
          `Successfully added ${data.credits} credits to your account!`
        );
      }
    },
    onError: (err: any) => {
      const msg = err.response?.data?.error?.message || err.message || "Failed to create checkout session";
      toast.error("Checkout Failed", msg);
    },
  });
}

