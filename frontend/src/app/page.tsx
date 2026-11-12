"use client";

import * as React from "react";
import Link from "next/link";
import Script from "next/script";
import { useRouter } from "next/navigation";
import {
  Link2,
  Download,
  FileText,
  Sparkles,
  Scissors,
  Zap,
  Target,
  MessageSquare,
  Layers,
  ArrowRight,
  Play,
  Check,
  CheckCircle2,
} from "lucide-react";
import { Logo } from "@/components/layout/logo";
import { useAuth } from "@/hooks/use-auth";

export default function LandingPage() {
  const router = useRouter();
  const { signInWithGoogle, user } = useAuth();
  const [isLoggingIn, setIsLoggingIn] = React.useState(false);
  const [gsiLoaded, setGsiLoaded] = React.useState(false);

  const googleClientId = process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID || "";

  // If already authenticated, redirect immediately to create-job
  React.useEffect(() => {
    if (user) {
      router.replace("/create-job");
    }
  }, [user, router]);

  const handleCredentialResponse = React.useCallback(
    async (response: { credential: string }) => {
      setIsLoggingIn(true);
      try {
        await signInWithGoogle(response.credential);
        router.push("/create-job");
      } catch (err) {
        console.error("Google sign-in error:", err);
        router.push("/signin");
      } finally {
        setIsLoggingIn(false);
      }
    },
    [signInWithGoogle, router]
  );

  React.useEffect(() => {
    if (gsiLoaded && googleClientId && typeof window !== "undefined" && window.google) {
      try {
        window.google.accounts.id.initialize({
          client_id: googleClientId,
          callback: handleCredentialResponse,
          auto_select: false,
        });
      } catch (e) {
        console.error("Error initializing Google Identity Services:", e);
      }
    }
  }, [gsiLoaded, googleClientId, handleCredentialResponse]);

  const handleGoogleLogin = () => {
    if (googleClientId && typeof window !== "undefined" && window.google?.accounts?.id) {
      try {
        window.google.accounts.id.prompt((notification: any) => {
          if (notification?.isNotDisplayed?.() || notification?.isSkippedMoment?.()) {
            router.push("/signin");
          }
        });
        return;
      } catch {
        // Fallback to signin page
      }
    }
    router.push("/signin");
  };

  return (
    <div className="relative min-h-screen bg-[#07080B] text-[#F8FAFC] flex flex-col justify-between overflow-x-hidden">
      <Script
        src="https://accounts.google.com/gsi/client"
        strategy="afterInteractive"
        onLoad={() => setGsiLoaded(true)}
      />
      {/* Ambient Crimson Mesh Backlights */}
      <div className="fixed inset-0 pointer-events-none z-0">
        <div className="absolute -top-32 left-1/2 -translate-x-1/2 w-[900px] h-[550px] bg-red-600/12 rounded-full blur-[160px]" />
        <div className="absolute top-1/4 -right-20 w-[500px] h-[500px] bg-red-700/10 rounded-full blur-[140px]" />
        <div className="absolute bottom-10 -left-20 w-[600px] h-[600px] bg-red-900/10 rounded-full blur-[160px]" />
      </div>

      {/* Top Navigation Bar */}
      <header className="relative z-20 flex h-20 items-center justify-between px-6 sm:px-12 max-w-7xl w-full mx-auto">
        <Logo size="default" href="/" />

        {/* Center Links */}
        <nav className="hidden md:flex items-center gap-8 text-sm font-medium text-[#94A3B8]">
          <a href="#features" className="hover:text-white transition-colors">
            Features
          </a>
          <a href="#how-it-works" className="hover:text-white transition-colors">
            How It Works
          </a>
          <a href="#pricing" className="hover:text-white transition-colors">
            Pricing
          </a>
        </nav>

        {/* Right CTA */}
        <div className="flex items-center gap-3">
          <button
            onClick={handleGoogleLogin}
            disabled={isLoggingIn}
            className="flex items-center gap-2.5 rounded-full border border-[#23293D] bg-[#0E111A]/90 px-4 py-2 text-xs font-semibold text-white hover:border-red-500/40 hover:bg-[#141824] transition-all duration-200 cursor-pointer shadow-sm"
          >
            {/* Google Colorful G SVG */}
            <svg className="h-3.5 w-3.5" viewBox="0 0 24 24">
              <path
                fill="#4285F4"
                d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
              />
              <path
                fill="#34A853"
                d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
              />
              <path
                fill="#FBBC05"
                d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22.81-.63z"
              />
              <path
                fill="#EA4335"
                d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.52 6.16-4.52z"
              />
            </svg>
            <span>{isLoggingIn ? "Signing In..." : "Log in with Google"}</span>
          </button>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative z-10 max-w-7xl mx-auto px-6 sm:px-12 pt-8 pb-16 w-full">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
          {/* Left Hero Column */}
          <div className="lg:col-span-6 space-y-6 text-left">
            {/* Tag pill */}
            <div className="inline-flex items-center gap-2 text-xs font-semibold tracking-wider text-red-400 uppercase">
              <span className="w-5 h-[1.5px] bg-red-500" />
              <span>AI Video Clipper</span>
            </div>

            {/* Main Headline */}
            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight text-white leading-[1.12]">
              Turn Long Videos into{" "}
              <span className="text-red-500 drop-shadow-[0_0_25px_rgba(239,68,68,0.4)]">
                Viral Clips, Automatically.
              </span>
            </h1>

            {/* Subtitle */}
            <p className="text-base sm:text-lg text-[#94A3B8] leading-relaxed max-w-xl">
              Give Julius a YouTube link or a video, and it will download, transcribe, find the best moments, and generate ready-to-post short clips with POVs and subtitles — all automatically.
            </p>

            {/* Primary Action Button */}
            <div className="pt-2">
              <button
                onClick={handleGoogleLogin}
                disabled={isLoggingIn}
                className="inline-flex items-center gap-3 rounded-full bg-gradient-to-r from-red-600 via-red-600 to-red-700 px-8 py-4 text-base font-bold text-white shadow-xl shadow-red-950/60 hover:from-red-500 hover:to-red-600 active:scale-95 transition-all duration-200 cursor-pointer border border-red-500/40 group"
              >
                {/* Google G icon inside white pill */}
                <div className="flex h-6 w-6 items-center justify-center rounded-full bg-white shadow-sm">
                  <svg className="h-3.5 w-3.5" viewBox="0 0 24 24">
                    <path
                      fill="#4285F4"
                      d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
                    />
                    <path
                      fill="#34A853"
                      d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
                    />
                    <path
                      fill="#FBBC05"
                      d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22.81-.63z"
                    />
                    <path
                      fill="#EA4335"
                      d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.52 6.16-4.52z"
                    />
                  </svg>
                </div>
                <span>Continue with Google</span>
                <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" />
              </button>
            </div>

            {/* Trust Checklist */}
            <div className="flex flex-wrap items-center gap-6 pt-3 text-xs text-[#94A3B8]">
              <div className="flex items-center gap-1.5">
                <Check className="h-4 w-4 text-red-500" />
                <span>No credit card required</span>
              </div>
              <div className="flex items-center gap-1.5">
                <Check className="h-4 w-4 text-red-500" />
                <span>Fast results</span>
              </div>
              <div className="flex items-center gap-1.5">
                <Check className="h-4 w-4 text-red-500" />
                <span>Auto subtitled & formatted</span>
              </div>
            </div>
          </div>

          {/* Right Hero Column: 3D App Mockup Preview */}
          <div className="lg:col-span-6 relative flex justify-center">
            {/* Glowing backdrop halo */}
            <div className="absolute inset-0 bg-red-600/20 rounded-3xl blur-[80px] pointer-events-none" />

            <div className="relative w-full rounded-2xl border border-red-500/30 bg-[#0C0E16]/95 p-4 sm:p-6 shadow-2xl shadow-red-950/50 backdrop-blur-xl">
              {/* Mini App Header */}
              <div className="flex items-center justify-between border-b border-[#1E2436] pb-4 mb-4">
                <div className="flex items-center gap-2">
                  <div className="h-5 w-5 rounded-md bg-red-600 flex items-center justify-center">
                    <Play className="h-2.5 w-2.5 fill-white text-white ml-0.5" />
                  </div>
                  <span className="font-bold text-xs text-white">Julius Engine</span>
                </div>
                <span className="text-[10px] text-red-400 font-medium px-2 py-0.5 rounded-full bg-red-500/10 border border-red-500/20">
                  Live Preview
                </span>
              </div>

              {/* Mini Grid: Ingest Card + Stacked Clip Showcase */}
              <div className="grid grid-cols-1 sm:grid-cols-12 gap-4 items-center">
                {/* Left Mini Ingest Form */}
                <div className="sm:col-span-7 rounded-xl border border-[#1E2436] bg-[#10131E] p-4 space-y-3">
                  <h4 className="text-xs font-bold text-white">New Clipping Job</h4>
                  <div className="flex gap-2">
                    <div className="flex-1 rounded-lg border border-red-500/40 bg-red-500/10 py-1 px-2 text-[10px] text-red-300 font-medium flex items-center justify-center gap-1">
                      <Play className="h-2.5 w-2.5 fill-current" /> YouTube Link
                    </div>
                    <div className="flex-1 rounded-lg border border-[#1E2436] bg-[#141824] py-1 px-2 text-[10px] text-[#64748B] flex items-center justify-center gap-1">
                      Upload Video
                    </div>
                  </div>
                  <div className="rounded-lg border border-[#1E2436] bg-[#0A0C13] p-2 text-[10px] text-[#94A3B8] font-mono truncate">
                    https://youtube.com/watch?v=dQw4w9Wg...
                  </div>
                  <div className="grid grid-cols-3 gap-1.5 text-[9px] text-[#94A3B8]">
                    <div className="rounded border border-[#1E2436] p-1 text-center">5 clips</div>
                    <div className="rounded border border-[#1E2436] p-1 text-center">English</div>
                    <div className="rounded border border-[#1E2436] p-1 text-center">Hindi POV</div>
                  </div>
                  <div className="w-full rounded-lg bg-red-600 py-1.5 text-center text-[10px] font-bold text-white shadow">
                    + Create Job
                  </div>
                </div>

                {/* Right Mini Vertical Clip Stack */}
                <div className="sm:col-span-5 relative flex justify-center">
                  <div className="relative aspect-[9/16] w-36 rounded-xl border-2 border-red-500 shadow-xl shadow-red-900/40 overflow-hidden bg-black group">
                    <img
                      src="https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&w=400&q=80"
                      alt="Preview clip"
                      className="h-full w-full object-cover brightness-75"
                    />
                    {/* Burned Red Subtitle Overlay */}
                    <div className="absolute top-4 inset-x-2 text-center">
                      <span className="font-extrabold text-[10px] text-red-500 tracking-wider uppercase drop-shadow-[0_2px_4px_rgba(0,0,0,0.9)]">
                        AI WON&apos;T REPLACE YOU
                      </span>
                    </div>
                    {/* Play button */}
                    <div className="absolute inset-0 flex items-center justify-center">
                      <div className="h-8 w-8 rounded-full bg-red-600/90 flex items-center justify-center shadow-lg">
                        <Play className="h-3.5 w-3.5 fill-white ml-0.5" />
                      </div>
                    </div>
                    {/* Duration badge */}
                    <div className="absolute bottom-2 right-2 rounded bg-black/80 px-1.5 py-0.5 text-[9px] font-mono text-white">
                      0:56
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* "How It Works" Section */}
      <section id="how-it-works" className="relative z-10 max-w-7xl mx-auto px-6 sm:px-12 py-16 w-full border-t border-[#161A26]">
        <div className="text-center mb-12">
          <h2 className="text-2xl sm:text-3xl font-extrabold text-white">
            How It <span className="text-red-500">Works</span>
          </h2>
          <p className="mt-2 text-xs sm:text-sm text-[#94A3B8]">
            From raw input to ready-to-post 9:16 vertical shorts in 5 automated steps.
          </p>
        </div>

        {/* 5-Stage Stepper Flow */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4 relative">
          {/* Step 1: Ingest */}
          <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A] p-5 relative group hover:border-red-500/40 transition-all">
            <div className="h-10 w-10 rounded-xl bg-red-500/10 text-red-400 flex items-center justify-center mb-3">
              <Link2 className="h-5 w-5" />
            </div>
            <h4 className="text-sm font-bold text-white">Ingest</h4>
            <p className="mt-1 text-xs text-[#94A3B8]">YouTube link or video</p>
          </div>

          {/* Step 2: Download */}
          <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A] p-5 relative group hover:border-red-500/40 transition-all">
            <div className="h-10 w-10 rounded-xl bg-red-500/10 text-red-400 flex items-center justify-center mb-3">
              <Download className="h-5 w-5" />
            </div>
            <h4 className="text-sm font-bold text-white">Download</h4>
            <p className="mt-1 text-xs text-[#94A3B8]">Video & audio (yt-dlp)</p>
          </div>

          {/* Step 3: Transcribe */}
          <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A] p-5 relative group hover:border-red-500/40 transition-all">
            <div className="h-10 w-10 rounded-xl bg-red-500/10 text-red-400 flex items-center justify-center mb-3">
              <FileText className="h-5 w-5" />
            </div>
            <h4 className="text-sm font-bold text-white">Transcribe</h4>
            <p className="mt-1 text-xs text-[#94A3B8]">Word-level timestamps</p>
          </div>

          {/* Step 4: Analyze */}
          <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A] p-5 relative group hover:border-red-500/40 transition-all">
            <div className="h-10 w-10 rounded-xl bg-red-500/10 text-red-400 flex items-center justify-center mb-3">
              <Sparkles className="h-5 w-5" />
            </div>
            <h4 className="text-sm font-bold text-white">Analyze</h4>
            <p className="mt-1 text-xs text-[#94A3B8]">Find best moments (LLM)</p>
          </div>

          {/* Step 5: Render */}
          <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A] p-5 relative group hover:border-red-500/40 transition-all">
            <div className="h-10 w-10 rounded-xl bg-red-500/10 text-red-400 flex items-center justify-center mb-3">
              <Scissors className="h-5 w-5" />
            </div>
            <h4 className="text-sm font-bold text-white">Render</h4>
            <p className="mt-1 text-xs text-[#94A3B8]">Viral clips with POVs & subtitles</p>
          </div>
        </div>
      </section>

      {/* Feature Highlights Grid */}
      <section id="features" className="relative z-10 max-w-7xl mx-auto px-6 sm:px-12 py-16 w-full border-t border-[#161A26]">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
          <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A]/80 p-6">
            <div className="h-10 w-10 rounded-xl bg-red-500/10 text-red-400 flex items-center justify-center mb-4">
              <Zap className="h-5 w-5" />
            </div>
            <h3 className="text-sm font-bold text-white">Fully Automated</h3>
            <p className="mt-1.5 text-xs text-[#94A3B8] leading-relaxed">
              From link to ready-to-post clips without touching a video editor.
            </p>
          </div>

          <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A]/80 p-6">
            <div className="h-10 w-10 rounded-xl bg-red-500/10 text-red-400 flex items-center justify-center mb-4">
              <Target className="h-5 w-5" />
            </div>
            <h3 className="text-sm font-bold text-white">Smart Moment Detection</h3>
            <p className="mt-1.5 text-xs text-[#94A3B8] leading-relaxed">
              LLMs find the most engaging segments and rank virality score.
            </p>
          </div>

          <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A]/80 p-6">
            <div className="h-10 w-10 rounded-xl bg-red-500/10 text-red-400 flex items-center justify-center mb-4">
              <MessageSquare className="h-5 w-5" />
            </div>
            <h3 className="text-sm font-bold text-white">POV + Subtitles</h3>
            <p className="mt-1.5 text-xs text-[#94A3B8] leading-relaxed">
              Add bilingual POV hooks and animated subtitles to keep viewers hooked.
            </p>
          </div>

          <div className="rounded-2xl border border-[#1A1F2E] bg-[#0E111A]/80 p-6">
            <div className="h-10 w-10 rounded-xl bg-red-500/10 text-red-400 flex items-center justify-center mb-4">
              <Layers className="h-5 w-5" />
            </div>
            <h3 className="text-sm font-bold text-white">Batch Generation</h3>
            <p className="mt-1.5 text-xs text-[#94A3B8] leading-relaxed">
              Create multiple vertical clips in a single job with progressive rendering.
            </p>
          </div>
        </div>
      </section>

      {/* Simple Footer */}
      <footer className="relative z-10 border-t border-[#161A26] py-8 text-center text-xs text-[#64748B]">
        <div className="max-w-7xl mx-auto px-6 flex flex-col sm:flex-row items-center justify-between gap-4">
          <Logo size="sm" href="/" />
          <p>© 2026 Julius AI Video Engine. All rights reserved.</p>
          <div className="flex items-center gap-6">
            <a href="#how-it-works" className="hover:text-white transition-colors">How It Works</a>
            <a href="#features" className="hover:text-white transition-colors">Features</a>
            <Link href="/signin" className="hover:text-white transition-colors">Sign In</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
