"use client";

import * as React from "react";
import Link from "next/link";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Mail, ArrowLeft, CheckCircle2 } from "lucide-react";
import { forgotPasswordSchema, ForgotPasswordFormValues } from "@/lib/validations/auth";
import { authApi } from "@/lib/api/auth";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export default function ForgotPasswordPage() {
  const [isSubmitted, setIsSubmitted] = React.useState(false);
  const [submittedEmail, setSubmittedEmail] = React.useState("");

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ForgotPasswordFormValues>({
    resolver: zodResolver(forgotPasswordSchema),
    defaultValues: { email: "" },
  });

  const onSubmit = async (values: ForgotPasswordFormValues) => {
    try {
      await authApi.forgotPassword(values.email);
      setSubmittedEmail(values.email);
      setIsSubmitted(true);
    } catch {
      // Always treat as success to avoid user enumeration
      setSubmittedEmail(values.email);
      setIsSubmitted(true);
    }
  };

  if (isSubmitted) {
    return (
      <div className="text-center py-4">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-500/10 text-emerald-400 mb-4">
          <CheckCircle2 className="h-6 w-6" />
        </div>
        <h2 className="text-lg font-bold text-white mb-2">Check your inbox</h2>
        <p className="text-xs text-[#94A3B8] leading-relaxed mb-6">
          If an account exists for <span className="text-white font-medium">{submittedEmail}</span>, we have sent instructions to reset your password.
        </p>
        <Link href="/signin">
          <Button variant="secondary" className="w-full">
            <ArrowLeft className="mr-2 h-4 w-4" />
            Back to Sign In
          </Button>
        </Link>
      </div>
    );
  }

  return (
    <div>
      <div className="mb-6">
        <h1 className="text-xl font-bold tracking-tight text-white">
          Reset your password
        </h1>
        <p className="mt-1 text-xs text-[#94A3B8]">
          Enter your registered email address and we&apos;ll send you a password recovery link
        </p>
      </div>

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
        <div>
          <label className="block text-xs font-medium text-[#94A3B8] mb-1.5">
            Email address
          </label>
          <div className="relative">
            <Mail className="absolute left-3 top-3 h-4 w-4 text-[#64748B]" />
            <Input
              type="email"
              placeholder="you@company.com"
              className="pl-9"
              error={errors.email?.message}
              {...register("email")}
            />
          </div>
        </div>

        <Button
          type="submit"
          className="w-full mt-2"
          isLoading={isSubmitting}
        >
          Send Reset Link
        </Button>
      </form>

      <div className="mt-6 border-t border-[#1E2638] pt-4 text-center">
        <Link
          href="/signin"
          className="inline-flex items-center text-xs text-[#94A3B8] hover:text-white transition-colors"
        >
          <ArrowLeft className="mr-1.5 h-3.5 w-3.5" />
          Back to sign in
        </Link>
      </div>
    </div>
  );
}

