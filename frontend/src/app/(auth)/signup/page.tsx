"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Lock, Mail, User as UserIcon, CheckCircle2, ArrowRight } from "lucide-react";
import { signUpSchema, SignUpFormValues } from "@/lib/validations/auth";
import { useAuth } from "@/hooks/use-auth";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { toast } from "@/stores/use-toast";

export default function SignUpPage() {
  const router = useRouter();
  const { signUp, signIn } = useAuth();
  const [errorMsg, setErrorMsg] = React.useState<string | null>(null);

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<SignUpFormValues>({
    resolver: zodResolver(signUpSchema),
    defaultValues: {
      full_name: "",
      email: "",
      password: "",
      confirmPassword: "",
    },
  });

  const passwordVal = watch("password") || "";
  const hasMinLength = passwordVal.length >= 8;
  const hasNumber = /[0-9]/.test(passwordVal);
  const hasSpecial = /[^a-zA-Z0-9]/.test(passwordVal);

  const onSubmit = async (values: SignUpFormValues) => {
    setErrorMsg(null);
    try {
      await signUp({
        email: values.email,
        password: values.password,
        full_name: values.full_name || undefined,
      });

      // Auto sign in right after signup
      try {
        await signIn({ email: values.email, password: values.password });
        toast.success("Account created!", "Welcome to Julius.");
        router.push("/dashboard");
      } catch {
        toast.success("Account created!", "Please sign in to proceed.");
        router.push("/signin");
      }
    } catch (err: unknown) {
      const errObj = err as Error;
      setErrorMsg(errObj.message || "Could not register account. Email may already be in use.");
    }
  };

  return (
    <div>
      <div className="mb-6">
        <h1 className="text-xl font-bold tracking-tight text-white">
          Create your account
        </h1>
        <p className="mt-1 text-xs text-[#94A3B8]">
          Start producing viral clips with AI transcription and smart subtitles
        </p>
      </div>

      {errorMsg && (
        <div className="mb-4 rounded-xl border border-red-500/20 bg-red-500/10 p-3 text-xs text-red-400">
          {errorMsg}
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-3.5">
        <div>
          <label className="block text-xs font-medium text-[#94A3B8] mb-1">
            Full name (optional)
          </label>
          <div className="relative">
            <UserIcon className="absolute left-3 top-3 h-4 w-4 text-[#64748B]" />
            <Input
              placeholder="Alex Rivers"
              className="pl-9"
              error={errors.full_name?.message}
              {...register("full_name")}
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-[#94A3B8] mb-1">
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

        <div>
          <label className="block text-xs font-medium text-[#94A3B8] mb-1">
            Password
          </label>
          <div className="relative">
            <Lock className="absolute left-3 top-3 h-4 w-4 text-[#64748B]" />
            <Input
              type="password"
              placeholder="At least 8 characters"
              className="pl-9"
              error={errors.password?.message}
              {...register("password")}
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-[#94A3B8] mb-1">
            Confirm password
          </label>
          <div className="relative">
            <Lock className="absolute left-3 top-3 h-4 w-4 text-[#64748B]" />
            <Input
              type="password"
              placeholder="Repeat password"
              className="pl-9"
              error={errors.confirmPassword?.message}
              {...register("confirmPassword")}
            />
          </div>
        </div>

        {/* Password Strength Checklist */}
        <div className="rounded-lg bg-[#141A28] border border-[#1E2638] p-3 text-[11px] space-y-1.5 text-[#94A3B8]">
          <p className="font-semibold text-white text-xs mb-1">Password requirements:</p>
          <div className="flex items-center gap-1.5">
            <CheckCircle2
              className={`h-3.5 w-3.5 ${hasMinLength ? "text-emerald-400" : "text-[#475569]"}`}
            />
            <span className={hasMinLength ? "text-slate-200" : ""}>At least 8 characters</span>
          </div>
          <div className="flex items-center gap-1.5">
            <CheckCircle2
              className={`h-3.5 w-3.5 ${hasNumber ? "text-emerald-400" : "text-[#475569]"}`}
            />
            <span className={hasNumber ? "text-slate-200" : ""}>At least one numeric digit (0-9)</span>
          </div>
          <div className="flex items-center gap-1.5">
            <CheckCircle2
              className={`h-3.5 w-3.5 ${hasSpecial ? "text-emerald-400" : "text-[#475569]"}`}
            />
            <span className={hasSpecial ? "text-slate-200" : ""}>At least one special symbol (!@#$)</span>
          </div>
        </div>

        <Button
          type="submit"
          className="w-full mt-2"
          isLoading={isSubmitting}
        >
          Create Account
          <ArrowRight className="ml-2 h-4 w-4" />
        </Button>
      </form>

      <div className="mt-6 border-t border-[#1E2638] pt-4 text-center">
        <p className="text-xs text-[#94A3B8]">
          Already have an account?{" "}
          <Link
            href="/signin"
            className="font-medium text-indigo-400 hover:text-indigo-300 transition-colors"
          >
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}

