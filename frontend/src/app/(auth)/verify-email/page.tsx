"use client";

import * as React from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { CheckCircle2, AlertCircle, Loader2, ArrowRight } from "lucide-react";
import { authApi } from "@/lib/api/auth";
import { Button } from "@/components/ui/button";

function VerifyEmailContent() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token");

  const [isLoading, setIsLoading] = React.useState(true);
  const [isSuccess, setIsSuccess] = React.useState(false);
  const [errorMsg, setErrorMsg] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!token) {
      setIsLoading(false);
      setErrorMsg("No verification token was provided in the URL.");
      return;
    }

    const verify = async () => {
      try {
        await authApi.verifyEmail(token);
        setIsSuccess(true);
      } catch (err: unknown) {
        const errObj = err as Error;
        setErrorMsg(errObj.message || "Email verification failed or link expired.");
      } finally {
        setIsLoading(false);
      }
    };

    verify();
  }, [token]);

  if (isLoading) {
    return (
      <div className="text-center py-6">
        <Loader2 className="mx-auto h-8 w-8 animate-spin text-indigo-500 mb-3" />
        <h2 className="text-base font-semibold text-white">Verifying your email...</h2>
        <p className="text-xs text-[#94A3B8] mt-1">Please wait a moment</p>
      </div>
    );
  }

  if (isSuccess) {
    return (
      <div className="text-center py-4">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-500/10 text-emerald-400 mb-4">
          <CheckCircle2 className="h-6 w-6" />
        </div>
        <h2 className="text-lg font-bold text-white mb-2">Email verified successfully!</h2>
        <p className="text-xs text-[#94A3B8] mb-6">
          Your account is fully activated. You are ready to start creating viral short-form clips.
        </p>
        <Link href="/dashboard">
          <Button className="w-full">
            Go to Dashboard
            <ArrowRight className="ml-2 h-4 w-4" />
          </Button>
        </Link>
      </div>
    );
  }

  return (
    <div className="text-center py-4">
      <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-red-500/10 text-red-400 mb-4">
        <AlertCircle className="h-6 w-6" />
      </div>
      <h2 className="text-lg font-bold text-white mb-2">Verification failed</h2>
      <p className="text-xs text-[#94A3B8] mb-6">{errorMsg}</p>
      <Link href="/signin">
        <Button variant="secondary" className="w-full">
          Back to Sign In
        </Button>
      </Link>
    </div>
  );
}

export default function VerifyEmailPage() {
  return (
    <React.Suspense fallback={<div className="text-center text-sm text-[#94A3B8]">Loading verification...</div>}>
      <VerifyEmailContent />
    </React.Suspense>
  );
}

