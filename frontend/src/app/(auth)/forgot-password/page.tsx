"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function ForgotPasswordPage() {
  const router = useRouter();

  useEffect(() => {
    router.replace("/signin");
  }, [router]);

  return (
    <div className="flex items-center justify-center p-8 text-xs text-[#94A3B8]">
      Redirecting to Google Sign-In...
    </div>
  );
}
