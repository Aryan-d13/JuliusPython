import { apiClient, getApiBaseUrl } from "./client";

export interface CreditBalance {
  wallet_id: string;
  user_id: string;
  available_balance: number;
  reserved_balance: number;
  total_balance: number;
  lifetime_purchased: number;
  lifetime_consumed: number;
  lifetime_promotional: number;
  cost_per_reel: number;
}

export interface CreditPackage {
  id: string;
  name: string;
  credits: number;
  price_usd_cents: number;
  price_inr_paise: number;
  price_usd_formatted: string;
  price_inr_formatted: string;
  price_per_clip_usd: number;
  badge: string | null;
  paddle_price_id: string | null;
}

export interface CreditEstimate {
  target_clip_count: number;
  credits_per_reel: number;
  estimated_credits: number;
  has_sufficient_credits: boolean;
  available_balance: number;
}

export interface CreateCheckoutPayload {
  package_id: string;
  provider?: "paddle" | "razorpay" | "mock";
  return_url?: string;
}

export interface CreateCheckoutResult {
  checkout_url?: string | null;
  order_id?: string | null;
  provider: string;
  currency: string;
  amount: number;
  client_token?: string | null;
  package_id: string;
  credits: number;
}

export interface RazorpayVerificationPayload {
  razorpay_order_id: string;
  razorpay_payment_id: string;
  razorpay_signature: string;
}

export interface RazorpayVerificationResult {
  success: boolean;
  order_id: string;
  payment_id: string;
  credits_awarded: number;
  available_balance: number;
}

export interface LedgerEntry {
  id: string;
  amount: number;
  balance_after: number;
  transaction_type: string;
  reference_id: string | null;
  description: string;
  metadata: Record<string, any>;
  created_at: string;
}

export interface LedgerHistoryResponse {
  items: LedgerEntry[];
  total: number;
  limit: number;
  offset: number;
}

export const creditsApi = {
  async getBalance(): Promise<CreditBalance> {
    const res = await apiClient.get<CreditBalance>("/credits/balance");
    return res.data;
  },

  async getPackages(): Promise<CreditPackage[]> {
    const res = await apiClient.get<CreditPackage[]>("/credits/packages");
    return res.data;
  },

  async getEstimate(targetClipCount: number): Promise<CreditEstimate> {
    const res = await apiClient.get<CreditEstimate>("/credits/estimate", {
      params: { target_clip_count: targetClipCount },
    });
    return res.data;
  },

  async getTransactions(limit = 50, offset = 0): Promise<LedgerHistoryResponse> {
    const res = await apiClient.get<LedgerHistoryResponse>("/credits/transactions", {
      params: { limit, offset },
    });
    return res.data;
  },

  async createCheckout(payload: CreateCheckoutPayload): Promise<CreateCheckoutResult> {
    const res = await apiClient.post<CreateCheckoutResult>("/credits/checkout", payload);
    return res.data;
  },

  async verifyRazorpayPayment(payload: RazorpayVerificationPayload): Promise<RazorpayVerificationResult> {
    const res = await apiClient.post<RazorpayVerificationResult>("/payments/verify/razorpay", payload);
    return res.data;
  },
};
