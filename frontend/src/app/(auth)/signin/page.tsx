"use client";

import * as React from "react";
import Script from "next/script";
import { useRouter, useSearchParams } from "next/navigation";
import { Loader2, ShieldCheck, AlertCircle, Wrench } from "lucide-react";
import { useAuth } from "@/hooks/use-auth";
import { toast } from "@/stores/use-toast";

function SignInContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const redirectPath = searchParams.get("redirect") || "/create-job";

  const { signInWithGoogle, signInWithDevMock, user } = useAuth();
  const [errorMsg, setErrorMsg] = React.useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = React.useState(false);
  const [gsiLoaded, setGsiLoaded] = React.useState(false);
  const googleBtnRef = React.useRef<HTMLDivElement>(null);

  const googleClientId = process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID || "";
  const enableDevMock = process.env.NEXT_PUBLIC_ENABLE_DEV_MOCK_AUTH === "true";

  // If already authenticated, redirect to workspace
  React.useEffect(() => {
    if (user) {
      window.location.href = redirectPath;
    }
  }, [user, redirectPath]);

  const handleCredentialResponse = async (response: { credential: string }) => {
    setErrorMsg(null);
    setIsSubmitting(true);
    try {
      await signInWithGoogle(response.credential);
      toast.success("Welcome to Julius!", "Successfully signed in with Google.");
      window.location.href = redirectPath;
    } catch (err: unknown) {
      const error = err as Error;
      if (error.message?.includes("Network Error")) {
        setErrorMsg("Backend server is offline. Please ensure start_julius.bat is running on your machine.");
      } else {
        setErrorMsg(error.message || "Failed to sign in with Google.");
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const responseHandlerRef = React.useRef(handleCredentialResponse);
  responseHandlerRef.current = handleCredentialResponse;

  const hasRenderedRef = React.useRef(false);

  const renderGoogleButton = React.useCallback(() => {
    if (
      typeof window === "undefined" ||
      !window.google ||
      !googleClientId ||
      !googleBtnRef.current ||
      hasRenderedRef.current
    ) {
      return;
    }

    try {
      window.google.accounts.id.initialize({
        client_id: googleClientId,
        callback: (res: { credential: string }) => responseHandlerRef.current(res),
        auto_select: false,
        cancel_on_tap_outside: true,
        use_fedcm_for_prompt: false,
      });

      googleBtnRef.current.innerHTML = "";
      window.google.accounts.id.renderButton(googleBtnRef.current, {
        theme: "filled_black",
        size: "large",
        shape: "pill",
        text: "continue_with",
        width: 280,
      });

      hasRenderedRef.current = true;
    } catch (e) {
      console.error("Failed to initialize Google Sign-In:", e);
    }
  }, [googleClientId]);

  React.useEffect(() => {
    if (!googleClientId) return;

    if (typeof window !== "undefined" && window.google) {
      renderGoogleButton();
      return;
    }

    const interval = setInterval(() => {
      if (typeof window !== "undefined" && window.google) {
        renderGoogleButton();
        clearInterval(interval);
      }
    }, 200);

    return () => clearInterval(interval);
  }, [googleClientId, renderGoogleButton]);

  const handleDevMockSignIn = async () => {
    setErrorMsg(null);
    setIsSubmitting(true);
    try {
      await signInWithDevMock("developer@julius.ai", "Julius Developer");
      toast.success("Signed in (Dev Mock)", "Authenticated via local development mock.");
      window.location.href = redirectPath;
    } catch (err: unknown) {
      const error = err as Error;
      setErrorMsg(error.message || "Dev mock sign-in failed.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div>
      <Script
        src="https://accounts.google.com/gsi/client"
        strategy="afterInteractive"
        onLoad={() => setGsiLoaded(true)}
      />

      <div className="mb-6 text-center">
        <div className="mx-auto mb-3.5 flex h-12 w-12 items-center justify-center rounded-xl bg-black border border-red-500/30 shadow-lg shadow-red-950/50 p-1 overflow-hidden">
          <img
            src="/julius-emblem-square.png"
            alt="Julius"
            className="h-full w-full object-contain"
          />
        </div>
        <h1 className="text-xl font-black uppercase tracking-wider text-white font-sans">
          Sign in to Julius
        </h1>
        <p className="mt-1.5 text-xs text-[#94A3B8] max-w-sm mx-auto leading-relaxed">
          Sign in with your Google account to access your isolated video processing pipelines and rendered clips.
        </p>
      </div>

      {errorMsg && (
        <div className="mb-5 flex items-start gap-2.5 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-400">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
          <span>{errorMsg}</span>
        </div>
      )}

      {isSubmitting ? (
        <div className="flex flex-col items-center justify-center py-8 space-y-3">
          <Loader2 className="h-7 w-7 animate-spin text-red-500" />
          <p className="text-xs text-[#94A3B8]">Authenticating with Google...</p>
        </div>
      ) : (
        <div className="space-y-4">
          {/* Official Google GIS Button Render Target */}
          {googleClientId ? (
            <div className="flex justify-center my-3 min-h-[44px]">
              <div ref={googleBtnRef} />
            </div>
          ) : (
            /* Fallback prompt when NEXT_PUBLIC_GOOGLE_CLIENT_ID is not configured */
            <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-3.5 text-xs text-amber-300">
              <div className="font-semibold mb-1 flex items-center gap-1.5">
                <AlertCircle className="h-4 w-4 shrink-0" />
                <span>Google Client ID required</span>
              </div>
              <p className="text-[11px] text-amber-400/90 leading-relaxed">
                Set <code className="bg-black/40 px-1 py-0.5 rounded text-white">NEXT_PUBLIC_GOOGLE_CLIENT_ID</code> in{" "}
                <code className="bg-black/40 px-1 py-0.5 rounded text-white">.env.local</code> to enable Google OAuth.
              </p>
            </div>
          )}

          {/* Dev Mock Auth Option (Strictly gated by NEXT_PUBLIC_ENABLE_DEV_MOCK_AUTH) */}
          {enableDevMock && (
            <div className="pt-4 border-t border-[#1C2130]">
              <div className="text-[10px] uppercase font-bold tracking-wider text-amber-400/90 mb-2 flex items-center justify-center gap-1.5">
                <Wrench className="h-3 w-3" />
                <span>Development Mode Mock Auth</span>
              </div>
              <button
                type="button"
                onClick={handleDevMockSignIn}
                disabled={isSubmitting}
                className="w-full flex items-center justify-center gap-2 rounded-xl border border-amber-500/40 bg-amber-500/10 py-2.5 px-4 text-xs font-semibold text-amber-200 hover:bg-amber-500/20 transition-all cursor-pointer shadow-sm"
              >
                <span>Sign in as Developer (Mock)</span>
              </button>
            </div>
          )}
        </div>
      )}

      <div className="mt-8 text-center text-[11px] text-[#64748B] leading-relaxed">
        By continuing, you agree to Julius Terms of Service and Privacy Policy.
        Each user&apos;s videos, transcripts, and clips are encrypted and strictly isolated.
      </div>
    </div>
  );
}

export default function SignInPage() {
  return (
    <React.Suspense
      fallback={
        <div className="flex flex-col items-center justify-center py-12 space-y-3">
          <Loader2 className="h-6 w-6 animate-spin text-red-500" />
          <p className="text-xs text-[#94A3B8]">Loading sign in...</p>
        </div>
      }
    >
      <SignInContent />
    </React.Suspense>
  );
}
