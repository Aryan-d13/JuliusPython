"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Lock, Mail, ArrowRight } from "lucide-react";
import { signInSchema, SignInFormValues } from "@/lib/validations/auth";
import { useAuth } from "@/hooks/use-auth";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { toast } from "@/stores/use-toast";

export default function SignInPage() {
  const router = useRouter();
  const { signIn } = useAuth();
  const [errorMsg, setErrorMsg] = React.useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<SignInFormValues>({
    resolver: zodResolver(signInSchema),
    defaultValues: {
      email: "",
      password: "",
    },
  });

  const onSubmit = async (values: SignInFormValues) => {
    setErrorMsg(null);
    try {
      await signIn(values);
      toast.success("Welcome back!", "Successfully signed in to Julius.");
      router.push("/dashboard");
    } catch (err: unknown) {
      const errObj = err as Error;
      setErrorMsg(errObj.message || "Invalid email or password.");
    }
  };

  return (
    <div>
      <div className="mb-6">
        <h1 className="text-xl font-bold tracking-tight text-white">
          Sign in to your account
        </h1>
        <p className="mt-1 text-xs text-[#94A3B8]">
          Enter your email and password to access your video pipelines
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
          <div className="flex items-center justify-between mb-1.5">
            <label className="block text-xs font-medium text-[#94A3B8]">
              Password
            </label>
            <Link
              href="/forgot-password"
              className="text-xs text-indigo-400 hover:text-indigo-300 transition-colors"
            >
              Forgot password?
            </Link>
          </div>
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

        <Button
          type="submit"
          className="w-full mt-2"
          isLoading={isSubmitting}
        >
          Sign In
          <ArrowRight className="ml-2 h-4 w-4" />
        </Button>
      </form>

      <div className="mt-6 border-t border-[#1E2638] pt-4 text-center">
        <p className="text-xs text-[#94A3B8]">
          Don&apos;t have an account?{" "}
          <Link
            href="/signup"
            className="font-medium text-indigo-400 hover:text-indigo-300 transition-colors"
          >
            Create account
          </Link>
        </p>
      </div>
    </div>
  );
}

