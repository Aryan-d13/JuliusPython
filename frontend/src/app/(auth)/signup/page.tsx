"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function SignUpPage() {
  const router = useRouter();

  useEffect(() => {
    // Standard email/password signup is disabled; Google OAuth is the sole entry point.
    router.replace("/signin");
  }, [router]);

  return (
    <div className="flex items-center justify-center p-8 text-xs text-[#94A3B8]">
      Redirecting to Google Sign-In...
    </div>
  );
}
