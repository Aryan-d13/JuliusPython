"use client";

import * as React from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import {
  User,
  Lock,
  Cpu,
  CheckCircle2,
  AlertCircle,
  Save,
  KeyRound,
  ShieldCheck,
  Coins,
  CreditCard,
  Receipt,
  ArrowUpRight,
  ArrowDownLeft,
  RefreshCcw,
} from "lucide-react";
import { useAuth } from "@/hooks/use-auth";
import { authApi } from "@/lib/api/auth";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { toast } from "@/stores/use-toast";
import { useCreditBalance, useCreditTransactions } from "@/hooks/use-credits";
import { CreditStoreModal } from "@/components/billing/credit-store-modal";

const profileSchema = z.object({
  full_name: z.string().min(2, "Name must be at least 2 characters"),
});

type ProfileFormValues = z.infer<typeof profileSchema>;

const passwordSchema = z
  .object({
    current_password: z.string().min(1, "Current password is required"),
    new_password: z
      .string()
      .min(8, "New password must be at least 8 characters")
      .regex(/[0-9]/, "Must contain at least one number")
      .regex(/[^a-zA-Z0-9]/, "Must contain at least one special symbol"),
    confirm_password: z.string().min(1, "Please confirm your new password"),
  })
  .refine((data) => data.new_password === data.confirm_password, {
    message: "New passwords do not match",
    path: ["confirm_password"],
  });

type PasswordFormValues = z.infer<typeof passwordSchema>;

export default function SettingsPage() {
  const { user, setUser } = useAuth();
  const { data: balance, refetch: refetchBalance } = useCreditBalance();
  const { data: transactions, isLoading: isLoadingTx, refetch: refetchTx } = useCreditTransactions(25, 0);
  const [storeModalOpen, setStoreModalOpen] = React.useState(false);

  // Profile Form
  const {
    register: registerProfile,
    handleSubmit: handleProfileSubmit,
    formState: { isSubmitting: isSubmittingProfile },
  } = useForm<ProfileFormValues>({
    resolver: zodResolver(profileSchema),
    values: {
      full_name: user?.full_name || "",
    },
  });

  // Password Form
  const {
    register: registerPassword,
    handleSubmit: handlePasswordSubmit,
    reset: resetPasswordForm,
    formState: { errors: passwordErrors, isSubmitting: isSubmittingPassword },
  } = useForm<PasswordFormValues>({
    resolver: zodResolver(passwordSchema),
    defaultValues: {
      current_password: "",
      new_password: "",
      confirm_password: "",
    },
  });

  const onUpdateProfile = async (values: ProfileFormValues) => {
    try {
      const updated = await authApi.updateProfile({ full_name: values.full_name });
      setUser(updated);
      toast.success("Profile updated", "Your display name has been saved.");
    } catch (err: unknown) {
      const errObj = err as Error;
      toast.error("Update failed", errObj.message);
    }
  };

  const onUpdatePassword = async (values: PasswordFormValues) => {
    try {
      await authApi.updatePassword({
        current_password: values.current_password,
        new_password: values.new_password,
      });
      resetPasswordForm();
      toast.success("Password updated", "Your account password has been changed.");
    } catch (err: unknown) {
      const errObj = err as Error;
      toast.error("Password update failed", errObj.message);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-8">
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-white">
          Account & Engine Settings
        </h2>
        <p className="text-xs text-[#94A3B8] mt-1">
          Manage your personal details, authentication credentials, and Julius AI processing engine configuration
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Profile Card */}
        <Card className="bg-[#0F131D] border-[#1E2638]">
          <CardHeader>
            <div className="flex items-center gap-2">
              <User className="h-4 w-4 text-indigo-400" />
              <CardTitle className="text-sm font-semibold">User Profile</CardTitle>
            </div>
            <CardDescription className="text-xs">
              Manage your identity and notification preferences
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleProfileSubmit(onUpdateProfile)} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-[#94A3B8] mb-1.5">
                  Email Address
                </label>
                <div className="flex items-center gap-2">
                  <Input
                    value={user?.email || ""}
                    disabled
                    className="bg-[#0A0D14] opacity-70 cursor-not-allowed"
                  />
                  {user?.is_verified ? (
                    <Badge variant="success" className="shrink-0 gap-1">
                      <ShieldCheck className="h-3 w-3" />
                      Verified
                    </Badge>
                  ) : (
                    <Badge variant="warning" className="shrink-0">
                      Unverified
                    </Badge>
                  )}
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-[#94A3B8] mb-1.5">
                  Display Name
                </label>
                <Input
                  placeholder="Your full name"
                  {...registerProfile("full_name")}
                />
              </div>

              <Button
                type="submit"
                size="sm"
                className="gap-2"
                isLoading={isSubmittingProfile}
              >
                <Save className="h-3.5 w-3.5" />
                <span>Save Profile</span>
              </Button>
            </form>
          </CardContent>
        </Card>

        {/* Credit Balance & Monetization Card */}
        <Card className="bg-[#0F131D] border-[#1E2638] lg:col-span-2">
          <CardHeader className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
            <div>
              <div className="flex items-center gap-2">
                <Coins className="h-4 w-4 text-amber-400" />
                <CardTitle className="text-sm font-semibold">Video Credits & Billing</CardTitle>
              </div>
              <CardDescription className="text-xs">
                Prepaid credit wallet. 10 credits per rendered viral clip.
              </CardDescription>
            </div>
            <div className="flex items-center gap-2">
              <Button
                size="sm"
                variant="outline"
                onClick={() => {
                  refetchBalance();
                  refetchTx();
                }}
                className="gap-1.5"
              >
                <RefreshCcw className="h-3 w-3" />
                <span>Refresh</span>
              </Button>
              <Button
                size="sm"
                onClick={() => setStoreModalOpen(true)}
                className="gap-1.5 bg-gradient-to-r from-red-600 to-red-700 hover:from-red-500 hover:to-red-600 text-white font-bold shadow-md shadow-red-950/40"
              >
                <Coins className="h-3.5 w-3.5" />
                <span>Buy Credits</span>
              </Button>
            </div>
          </CardHeader>
          <CardContent className="space-y-6">
            {/* Balance Metrics Grid */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div className="rounded-xl border border-[#1E2638] bg-[#0A0D14] p-3.5">
                <span className="text-[#64748B] block text-[10px] uppercase font-mono">Available Balance</span>
                <span className="text-xl font-black text-white mt-1 block">
                  {balance?.available_balance ?? 0}
                </span>
                <span className="text-[11px] text-emerald-400 mt-0.5 block">
                  ~{Math.floor((balance?.available_balance ?? 0) / 10)} clips ready
                </span>
              </div>

              <div className="rounded-xl border border-[#1E2638] bg-[#0A0D14] p-3.5">
                <span className="text-[#64748B] block text-[10px] uppercase font-mono">Reserved In-Flight</span>
                <span className="text-xl font-black text-amber-400 mt-1 block">
                  {balance?.reserved_balance ?? 0}
                </span>
                <span className="text-[11px] text-[#94A3B8] mt-0.5 block">Active rendering jobs</span>
              </div>

              <div className="rounded-xl border border-[#1E2638] bg-[#0A0D14] p-3.5">
                <span className="text-[#64748B] block text-[10px] uppercase font-mono">Lifetime Purchased</span>
                <span className="text-xl font-black text-white mt-1 block">
                  {balance?.lifetime_purchased ?? 0}
                </span>
                <span className="text-[11px] text-indigo-400 mt-0.5 block">Total bought</span>
              </div>

              <div className="rounded-xl border border-[#1E2638] bg-[#0A0D14] p-3.5">
                <span className="text-[#64748B] block text-[10px] uppercase font-mono">Lifetime Consumed</span>
                <span className="text-xl font-black text-white mt-1 block">
                  {balance?.lifetime_consumed ?? 0}
                </span>
                <span className="text-[11px] text-[#94A3B8] mt-0.5 block">
                  {Math.floor((balance?.lifetime_consumed ?? 0) / 10)} reels created
                </span>
              </div>
            </div>

            {/* Audit Ledger Table */}
            <div className="space-y-3">
              <div className="flex items-center gap-2">
                <Receipt className="h-4 w-4 text-[#94A3B8]" />
                <h4 className="text-xs font-bold text-white uppercase tracking-wider">
                  Transaction Audit Trail ({transactions?.total ?? 0})
                </h4>
              </div>

              {isLoadingTx ? (
                <div className="py-6 text-center text-xs text-[#94A3B8]">Loading transactions...</div>
              ) : !transactions?.items?.length ? (
                <div className="py-6 text-center text-xs text-[#64748B] bg-[#0A0D14] rounded-xl border border-[#1E2638]">
                  No credit transactions recorded yet. Purchase a pack to start clipping.
                </div>
              ) : (
                <div className="overflow-x-auto rounded-xl border border-[#1E2638]">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-[#0A0D14] text-[#64748B] font-mono uppercase text-[10px] border-b border-[#1E2638]">
                      <tr>
                        <th className="py-2.5 px-3">Date</th>
                        <th className="py-2.5 px-3">Type</th>
                        <th className="py-2.5 px-3">Amount</th>
                        <th className="py-2.5 px-3">Balance After</th>
                        <th className="py-2.5 px-3">Description</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#1A2234] bg-[#0D101A]">
                      {transactions.items.map((tx) => {
                        const isPositive = tx.amount > 0;
                        const isCapture = tx.transaction_type === "CAPTURE";
                        return (
                          <tr key={tx.id} className="hover:bg-[#121624] transition-colors">
                            <td className="py-2.5 px-3 text-[#94A3B8] whitespace-nowrap font-mono text-[11px]">
                              {new Date(tx.created_at).toLocaleDateString(undefined, {
                                month: "short",
                                day: "numeric",
                                hour: "2-digit",
                                minute: "2-digit",
                              })}
                            </td>
                            <td className="py-2.5 px-3 whitespace-nowrap">
                              <Badge
                                variant={
                                  tx.transaction_type === "PURCHASE"
                                    ? "success"
                                    : tx.transaction_type === "RESERVATION"
                                    ? "warning"
                                    : tx.transaction_type === "RELEASE"
                                    ? "secondary"
                                    : "default"
                                }
                                className="text-[10px] px-1.5 py-0"
                              >
                                {tx.transaction_type}
                              </Badge>
                            </td>
                            <td className="py-2.5 px-3 font-mono font-bold whitespace-nowrap">
                              <span
                                className={
                                  isPositive
                                    ? "text-emerald-400"
                                    : isCapture
                                    ? "text-red-400"
                                    : "text-amber-400"
                                }
                              >
                                {isPositive ? `+${tx.amount}` : tx.amount}
                              </span>
                            </td>
                            <td className="py-2.5 px-3 font-mono text-white whitespace-nowrap">
                              {tx.balance_after}
                            </td>
                            <td className="py-2.5 px-3 text-[#94A3B8] max-w-xs truncate">
                              {tx.description}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </CardContent>
        </Card>

        {/* Change Password Card */}
        <Card className="bg-[#0F131D] border-[#1E2638]">
          <CardHeader>
            <div className="flex items-center gap-2">
              <KeyRound className="h-4 w-4 text-indigo-400" />
              <CardTitle className="text-sm font-semibold">Security & Password</CardTitle>
            </div>
            <CardDescription className="text-xs">
              Update your account password with salted bcrypt encryption
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handlePasswordSubmit(onUpdatePassword)} className="space-y-3.5">
              <div>
                <label className="block text-xs font-medium text-[#94A3B8] mb-1">
                  Current Password
                </label>
                <Input
                  type="password"
                  placeholder="••••••••••••"
                  error={passwordErrors.current_password?.message}
                  {...registerPassword("current_password")}
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-[#94A3B8] mb-1">
                  New Password
                </label>
                <Input
                  type="password"
                  placeholder="Min 8 chars, 1 number, 1 symbol"
                  error={passwordErrors.new_password?.message}
                  {...registerPassword("new_password")}
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-[#94A3B8] mb-1">
                  Confirm New Password
                </label>
                <Input
                  type="password"
                  placeholder="Repeat new password"
                  error={passwordErrors.confirm_password?.message}
                  {...registerPassword("confirm_password")}
                />
              </div>

              <Button
                type="submit"
                size="sm"
                variant="secondary"
                className="gap-2"
                isLoading={isSubmittingPassword}
              >
                <Lock className="h-3.5 w-3.5" />
                <span>Update Password</span>
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>

      {/* Engine Architecture & Diagnostics Card */}
      <Card className="bg-[#0F131D] border-[#1E2638]">
        <CardHeader>
          <div className="flex items-center gap-2">
            <Cpu className="h-4 w-4 text-indigo-400" />
            <CardTitle className="text-sm font-semibold">Julius Engine Architecture</CardTitle>
          </div>
          <CardDescription className="text-xs">
            Active multi-stage pipeline configuration running across Phases 1–9
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
            <div className="rounded-xl border border-[#1E2638] bg-[#0A0D14] p-3.5">
              <span className="text-[#64748B] block text-[10px] uppercase font-mono">Transcription</span>
              <span className="font-semibold text-white mt-1 block">faster-whisper Turbo</span>
              <span className="text-[11px] text-emerald-400 mt-0.5 block">CTranslate2 CUDA / CPU</span>
            </div>

            <div className="rounded-xl border border-[#1E2638] bg-[#0A0D14] p-3.5">
              <span className="text-[#64748B] block text-[10px] uppercase font-mono">Semantic AI</span>
              <span className="font-semibold text-white mt-1 block">Google Gemini 2.0 Flash</span>
              <span className="text-[11px] text-indigo-400 mt-0.5 block">Structured Hook Scoring</span>
            </div>

            <div className="rounded-xl border border-[#1E2638] bg-[#0A0D14] p-3.5">
              <span className="text-[#64748B] block text-[10px] uppercase font-mono">Rendering & Filter</span>
              <span className="font-semibold text-white mt-1 block">FFmpeg + NVENC</span>
              <span className="text-[11px] text-purple-400 mt-0.5 block">ASS Karaoke Highlighting</span>
            </div>

            <div className="rounded-xl border border-[#1E2638] bg-[#0A0D14] p-3.5">
              <span className="text-[#64748B] block text-[10px] uppercase font-mono">Queue & Telemetry</span>
              <span className="font-semibold text-white mt-1 block">Redis Streams 7.0</span>
              <span className="text-[11px] text-amber-400 mt-0.5 block">SSE Last-Event-ID Replay</span>
            </div>
          </div>
        </CardContent>
      </Card>

      <CreditStoreModal
        open={storeModalOpen}
        onOpenChange={setStoreModalOpen}
      />
    </div>
  );
}

