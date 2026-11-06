"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Lock, ArrowRight, CheckCircle2 } from "lucide-react";
import { resetPasswordSchema, ResetPasswordFormValues } from "@/lib/validations/auth";
import { authApi } from "@/lib/api/auth";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { toast } from "@/stores/use-toast";

function ResetPasswordForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const token = searchParams.get("token") || "";

  const [errorMsg, setErrorMsg] = React.useState<string | null>(null);
  const [isSuccess, setIsSuccess] = React.useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ResetPasswordFormValues>({
    resolver: zodResolver(resetPasswordSchema),
    defaultValues: {
      password: "",
      confirmPassword: "",
    },
  });

  const onSubmit = async (values: ResetPasswordFormValues) => {
    if (!token) {
      setErrorMsg("Missing reset token. Please check your reset link.");
      return;
    }

    setErrorMsg(null);
    try {
      await authApi.resetPassword({
        token,
        new_password: values.password,
      });
      setIsSuccess(true);
      toast.success("Password reset!", "You can now sign in with your new password.");
      setTimeout(() => router.push("/signin"), 2500);
    } catch (err: unknown) {
      const errObj = err as Error;
      setErrorMsg(errObj.message || "Failed to reset password. The link may have expired.");
    }
  };

  if (isSuccess) {
    return (
      <div className="text-center py-4">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-500/10 text-emerald-400 mb-4">
          <CheckCircle2 className="h-6 w-6" />
        </div>
        <h2 className="text-lg font-bold text-white mb-2">Password reset complete</h2>
        <p className="text-xs text-[#94A3B8] mb-6">
          Your credentials have been securely updated. Redirecting to sign in...
        </p>
        <Link href="/signin">
          <Button className="w-full">Sign In Now</Button>
        </Link>
      </div>
    );
  }

  return (
    <div>
      <div className="mb-6">
        <h1 className="text-xl font-bold tracking-tight text-white">
          Create new password
        </h1>
        <p className="mt-1 text-xs text-[#94A3B8]">
          Choose a strong password with at least 8 characters, a number, and a symbol
        </p>
      </div>

      {errorMsg && (
        <div className="mb-4 rounded-xl border border-red-500/20 bg-red-500/10 p-3 text-xs text-red-400">
          {errorMsg}
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
        <div>
          <label className="block text-xs font-medium text-[#94A3B8] mb-1.5">
            New password
          </label>
          <div className="relative">
            <Lock className="absolute left-3 top-3 h-4 w-4 text-[#64748B]" />
            <Input
              type="password"
              placeholder="••••••••••••"
              className="pl-9"
              error={errors.password?.message}
              {...register("password")}
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-[#94A3B8] mb-1.5">
            Confirm new password
          </label>
          <div className="relative">
            <Lock className="absolute left-3 top-3 h-4 w-4 text-[#64748B]" />
            <Input
              type="password"
              placeholder="••••••••••••"
              className="pl-9"
              error={errors.confirmPassword?.message}
              {...register("confirmPassword")}
            />
          </div>
        </div>

        <Button
          type="submit"
          className="w-full mt-2"
          isLoading={isSubmitting}
        >
          Update Password
          <ArrowRight className="ml-2 h-4 w-4" />
        </Button>
      </form>
    </div>
  );
}

export default function ResetPasswordPage() {
  return (
    <React.Suspense fallback={<div className="text-center text-sm text-[#94A3B8]">Loading reset portal...</div>}>
      <ResetPasswordForm />
    </React.Suspense>
  );
}

