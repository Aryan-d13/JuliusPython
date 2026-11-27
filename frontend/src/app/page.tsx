"use client";

import * as React from "react";
import Link from "next/link";
import Script from "next/script";
import { useRouter } from "next/navigation";
import {
  Zap,
  Target,
  MessageSquare,
  Layers,
  ArrowRight,
  Play,
  Check,
  Coins,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { Logo } from "@/components/layout/logo";
import { useAuth } from "@/hooks/use-auth";
import { getApiBaseUrl } from "@/lib/api/client";
import type { CreditPackage } from "@/lib/api/credits";

const DEFAULT_PRICING_PACKAGES: CreditPackage[] = [
  {
    id: "starter_100",
    name: "Starter Pack",
    credits: 100,
    price_usd_cents: 1000,
    price_inr_paise: 79900,
    price_usd_formatted: "$10.00",
    price_inr_formatted: "₹799",
    price_per_clip_usd: 1.0,
    badge: null,
    paddle_price_id: null,
  },
  {
    id: "creator_500",
    name: "Creator Pack",
    credits: 500,
    price_usd_cents: 4000,
    price_inr_paise: 299900,
    price_usd_formatted: "$40.00",
    price_inr_formatted: "₹2,999",
    price_per_clip_usd: 0.8,
    badge: "Popular",
    paddle_price_id: null,
  },
  {
    id: "pro_1500",
    name: "Pro Studio",
    credits: 1500,
    price_usd_cents: 9900,
    price_inr_paise: 749900,
    price_usd_formatted: "$99.00",
    price_inr_formatted: "₹7,499",
    price_per_clip_usd: 0.66,
    badge: "Best Value",
    paddle_price_id: null,
  },
  {
    id: "studio_5000",
    name: "Agency Scale",
    credits: 5000,
    price_usd_cents: 24900,
    price_inr_paise: 1899900,
    price_usd_formatted: "$249.00",
    price_inr_formatted: "₹18,999",
    price_per_clip_usd: 0.5,
    badge: "Agency",
    paddle_price_id: null,
  },
];

export default function LandingPage() {
  const router = useRouter();
  const { user, checkAuth } = useAuth();
  const [packages, setPackages] = React.useState<CreditPackage[]>(DEFAULT_PRICING_PACKAGES);

  React.useEffect(() => {
    checkAuth();
  }, [checkAuth]);

  // Optionally sync live credit packages from public endpoint with silent fallback
  React.useEffect(() => {
    let active = true;
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 5000);

    fetch(`${getApiBaseUrl()}/api/v1/credits/packages`, {
      signal: controller.signal,
      headers: {
        Accept: "application/json",
        "ngrok-skip-browser-warning": "true",
      },
    })
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (active && Array.isArray(data) && data.length > 0) {
          setPackages(data);
        }
      })
      .catch(() => {
        // Silently keep default pricing packs if API is cold-starting or offline
      })
      .finally(() => {
        clearTimeout(timeoutId);
      });

    return () => {
      active = false;
      clearTimeout(timeoutId);
      controller.abort();
    };
  }, []);

  // If already authenticated, redirect immediately to create-job
  React.useEffect(() => {
    if (user) {
      window.location.href = "/create-job";
    }
  }, [user]);

  const handleGoogleLogin = () => {
    router.push("/signin");
  };

  return (
    <div className="relative min-h-screen bg-[#07080B] text-[#F8FAFC] flex flex-col justify-between overflow-x-hidden">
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
        <nav className="hidden sm:flex items-center gap-6 md:gap-8 text-sm font-medium text-[#94A3B8]">
          <a href="#features" className="hover:text-white transition-colors">
            Features
          </a>
          <a href="#pricing" className="hover:text-white transition-colors">
            Pricing
          </a>
        </nav>

        {/* Right CTA */}
        <div className="flex items-center gap-3">
          <button
            onClick={handleGoogleLogin}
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
            <span>Log in with Google</span>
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

      {/* Feature Highlights Grid */}
      <section id="features" className="scroll-mt-8 relative z-10 max-w-7xl mx-auto px-6 sm:px-12 py-16 w-full border-t border-[#161A26]">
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

      {/* Pricing Section */}
      <section id="pricing" className="scroll-mt-8 relative z-10 max-w-7xl mx-auto px-6 sm:px-12 py-16 w-full border-t border-[#161A26]">
        <div className="text-center space-y-3 mb-10">
          <div className="inline-flex items-center gap-2 text-xs font-semibold tracking-wider text-red-400 uppercase">
            <span className="w-5 h-[1.5px] bg-red-500" />
            <span>Simple Prepaid Pricing</span>
          </div>
          <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-white">
            Pay Per Clip.{" "}
            <span className="text-red-500 drop-shadow-[0_0_20px_rgba(239,68,68,0.3)]">
              Zero Subscriptions.
            </span>
          </h2>
          <p className="text-sm sm:text-base text-[#94A3B8] max-w-2xl mx-auto">
            10 credits = 1 ready-to-post 9:16 reel with AI hooks and burned-in subtitles. Credits never expire.
          </p>
        </div>

        {/* Free Welcome Bonus Banner */}
        <div className="mb-8 rounded-2xl border border-red-500/30 bg-gradient-to-r from-[#14111A] via-[#111420] to-[#0E111A] p-5 sm:p-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 shadow-lg shadow-red-950/20">
          <div className="flex items-start sm:items-center gap-4">
            <div className="h-11 w-11 rounded-xl bg-red-500/15 border border-red-500/30 flex items-center justify-center text-red-400 shrink-0">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-base font-bold text-white">Start Free with 30 Welcome Credits</span>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
                  Free on Signup
                </span>
              </div>
              <p className="text-xs sm:text-sm text-[#94A3B8] mt-1">
                Generate up to <strong className="text-white">3 viral clips</strong> right away — no credit card required.
              </p>
            </div>
          </div>
          <button
            onClick={handleGoogleLogin}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 rounded-xl bg-red-600 hover:bg-red-500 px-5 py-2.5 text-xs font-bold text-white shadow-md shadow-red-950/40 transition-all cursor-pointer shrink-0"
          >
            <span>Claim 30 Free Credits</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>

        {/* Credit Packs Grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
          {packages.map((pkg) => {
            const clipsCount = Math.floor(pkg.credits / 10);
            const perClipInr = Math.round(pkg.price_inr_paise / 100 / Math.max(clipsCount, 1));
            const isPopular = pkg.badge === "Popular";

            return (
              <div
                key={pkg.id}
                className={`relative flex flex-col justify-between rounded-2xl border p-6 transition-all duration-200 ${
                  isPopular
                    ? "border-red-500/70 bg-gradient-to-b from-[#171A28] to-[#0D1019] shadow-xl shadow-red-950/30 ring-1 ring-red-500/40"
                    : "border-[#1A1F2E] bg-[#0E111A]/85 hover:border-[#2A334D] hover:bg-[#111522]"
                }`}
              >
                {pkg.badge && (
                  <div className="absolute -top-3 right-4 px-2.5 py-0.5 rounded-full text-[10px] font-extrabold uppercase tracking-wider bg-gradient-to-r from-red-600 to-amber-600 text-white shadow-md">
                    {pkg.badge}
                  </div>
                )}

                <div className="space-y-4">
                  <div>
                    <h3 className="text-base font-bold text-white">{pkg.name}</h3>
                    <p className="text-xs text-[#94A3B8] mt-0.5">{clipsCount} vertical reels</p>
                  </div>

                  <div>
                    <div className="flex items-baseline gap-2">
                      <span className="text-3xl font-black text-white tracking-tight">
                        {pkg.price_inr_formatted}
                      </span>
                      <span className="text-xs text-[#64748B]">one-time</span>
                    </div>
                    <p className="text-xs text-emerald-400 font-semibold mt-1">
                      ₹{perClipInr} / clip
                    </p>
                  </div>

                  <div className="pt-4 border-t border-[#1A1F2E] space-y-2.5 text-xs text-[#94A3B8]">
                    <div className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-red-500 shrink-0" />
                      <span><strong className="text-white">{pkg.credits.toLocaleString()}</strong> video credits</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-red-500 shrink-0" />
                      <span>Up to <strong className="text-white">{clipsCount}</strong> viral clips</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-red-500 shrink-0" />
                      <span>AI POV hooks &amp; dynamic subtitles</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-red-500 shrink-0" />
                      <span>Credits never expire</span>
                    </div>
                  </div>
                </div>

                <button
                  onClick={handleGoogleLogin}
                  className={`mt-6 w-full inline-flex items-center justify-center gap-2 rounded-xl py-2.5 px-4 text-xs font-bold transition-all cursor-pointer ${
                    isPopular
                      ? "bg-gradient-to-r from-red-600 to-red-700 hover:from-red-500 hover:to-red-600 text-white shadow-lg shadow-red-950/40"
                      : "border border-[#23293D] bg-[#141824] hover:border-red-500/40 hover:bg-[#191E2D] text-white"
                  }`}
                >
                  <Coins className="h-3.5 w-3.5" />
                  <span>Get {pkg.name}</span>
                </button>
              </div>
            );
          })}
        </div>

        {/* Bottom Payment Trust Bar */}
        <div className="mt-8 flex flex-wrap items-center justify-center gap-x-6 gap-y-2 text-xs text-[#64748B]">
          <div className="flex items-center gap-1.5">
            <ShieldCheck className="h-4 w-4 text-emerald-400" />
            <span>UPI / QR, Cards &amp; NetBanking via Razorpay</span>
          </div>
          <span>•</span>
          <span>Automatic credit refund if a render fails</span>
        </div>
      </section>

      {/* Simple Footer */}
      <footer className="relative z-10 border-t border-[#161A26] py-8 text-center text-xs text-[#64748B]">
        <div className="max-w-7xl mx-auto px-6 flex flex-col sm:flex-row items-center justify-between gap-4">
          <Logo size="sm" href="/" />
          <p>© 2026 Julius AI Video Engine. All rights reserved.</p>
          <div className="flex items-center gap-6">
            <a href="#features" className="hover:text-white transition-colors">Features</a>
            <a href="#pricing" className="hover:text-white transition-colors">Pricing</a>
            <Link href="/signin" className="hover:text-white transition-colors">Sign In</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
