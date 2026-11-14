"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Zap,
  Target,
  MessageSquare,
  Layers,
  ArrowRight,
  Play,
  Check,
  Sparkles,
  Film,
  Cpu,
  ShieldCheck,
  TrendingUp,
} from "lucide-react";
import { Logo } from "@/components/layout/logo";
import { useAuth } from "@/hooks/use-auth";

export default function LandingPage() {
  const router = useRouter();
  const { user, checkAuth } = useAuth();

  React.useEffect(() => {
    checkAuth();
  }, [checkAuth]);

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
    <div className="relative min-h-screen bg-[#050608] text-[#F8FAFC] flex flex-col justify-between overflow-x-hidden selection:bg-red-500/30 selection:text-white">
      {/* Cinematic Ambient Volumetric Crimson Backlights matching JuliusLogo */}
      <div className="fixed inset-0 pointer-events-none z-0 overflow-hidden">
        {/* Core central red aura */}
        <div className="absolute -top-40 left-1/2 -translate-x-1/2 w-[1100px] h-[650px] bg-gradient-to-b from-red-600/20 via-red-800/10 to-transparent rounded-full blur-[160px]" />
        {/* Left and right atmospheric film glows */}
        <div className="absolute top-1/3 -left-32 w-[600px] h-[600px] bg-red-950/20 rounded-full blur-[180px]" />
        <div className="absolute top-1/2 -right-32 w-[650px] h-[650px] bg-red-900/15 rounded-full blur-[180px]" />
        <div className="absolute -bottom-40 left-1/3 w-[800px] h-[500px] bg-red-950/15 rounded-full blur-[180px]" />
        {/* Subtle grid pattern overlay */}
        <div
          className="absolute inset-0 opacity-[0.03]"
          style={{
            backgroundImage: `radial-gradient(rgba(255, 255, 255, 0.25) 1px, transparent 1px)`,
            backgroundSize: "28px 28px",
          }}
        />
      </div>

      {/* Top Navigation Bar */}
      <header className="relative z-20 flex h-20 items-center justify-between px-6 sm:px-12 max-w-7xl w-full mx-auto border-b border-red-500/10 backdrop-blur-md">
        <Logo size="default" href="/" />

        {/* Center Links */}
        <nav className="hidden md:flex items-center gap-8 text-sm font-medium text-[#94A3B8]">
          <a
            href="#features"
            className="hover:text-white transition-colors duration-200"
          >
            Features
          </a>
          <a
            href="#pipeline"
            className="hover:text-white transition-colors duration-200"
          >
            Engine
          </a>
          <a
            href="#preview"
            className="hover:text-white transition-colors duration-200"
          >
            Studio
          </a>
        </nav>

        {/* Right CTA */}
        <div className="flex items-center gap-3">
          <button
            onClick={handleGoogleLogin}
            className="group flex items-center gap-2.5 rounded-full border border-red-500/30 bg-[#0C0E16]/90 px-4 py-2 text-xs font-semibold text-white hover:border-red-500/60 hover:bg-[#141824] hover:shadow-[0_0_20px_rgba(239,68,68,0.25)] transition-all duration-200 cursor-pointer shadow-sm active:scale-95"
          >
            {/* Google Colorful G SVG */}
            <svg className="h-3.5 w-3.5 shrink-0" viewBox="0 0 24 24">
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
      <section className="relative z-10 max-w-7xl mx-auto px-6 sm:px-12 pt-10 pb-20 w-full">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-8 items-center">
          {/* Left Hero Column */}
          <div className="lg:col-span-7 space-y-7 text-left">
            {/* Tag pill with new branding aesthetic */}
            <div className="inline-flex items-center gap-2.5 rounded-full border border-red-500/30 bg-red-950/30 px-3.5 py-1 text-xs font-semibold tracking-wider text-red-300 shadow-[0_0_15px_rgba(239,68,68,0.15)]">
              <span className="flex h-2 w-2 rounded-full bg-red-500 animate-pulse" />
              <span className="font-mono text-[11px] uppercase tracking-widest text-red-400 font-bold">
                AUTONOMOUS AI CINEMA ENGINE
              </span>
            </div>

            {/* Main Headline */}
            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-black tracking-tight text-white leading-[1.12]">
              Turn Long Videos Into{" "}
              <span className="bg-gradient-to-r from-red-500 via-rose-500 to-red-400 bg-clip-text text-transparent drop-shadow-[0_0_35px_rgba(239,68,68,0.45)]">
                Viral Vertical Clips.
              </span>
            </h1>

            {/* Subtitle */}
            <p className="text-base sm:text-lg text-[#94A3B8] leading-relaxed max-w-xl font-normal">
              Provide any YouTube link or upload a file. Julius extracts word-level timestamps with Whisper Turbo, ranks hooks with LLM virality intelligence, and burns animated karaoke subtitles into ready-to-post 9:16 shorts.
            </p>

            {/* Primary Action Button */}
            <div className="pt-2 flex flex-col sm:flex-row items-start sm:items-center gap-4">
              <button
                onClick={handleGoogleLogin}
                className="inline-flex items-center gap-3 rounded-full bg-gradient-to-r from-red-600 via-red-600 to-rose-700 px-8 py-4 text-base font-bold text-white shadow-xl shadow-red-950/60 hover:from-red-500 hover:to-rose-600 hover:shadow-[0_0_30px_rgba(239,68,68,0.4)] active:scale-95 transition-all duration-200 cursor-pointer border border-red-500/40 group"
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
                <span>Start Clipping with Google</span>
                <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" />
              </button>

              <span className="text-xs text-[#64748B] flex items-center gap-1.5 font-medium">
                <Check className="h-3.5 w-3.5 text-red-500" /> Free to use • No CC required
              </span>
            </div>

            {/* Feature Pills */}
            <div className="flex flex-wrap items-center gap-3 pt-2 text-xs">
              <span className="rounded-lg border border-red-500/20 bg-[#0E111A] px-3 py-1.5 text-slate-300 flex items-center gap-1.5 shadow-sm">
                <Cpu className="h-3.5 w-3.5 text-red-400" /> Whisper Turbo (16kHz)
              </span>
              <span className="rounded-lg border border-red-500/20 bg-[#0E111A] px-3 py-1.5 text-slate-300 flex items-center gap-1.5 shadow-sm">
                <Sparkles className="h-3.5 w-3.5 text-red-400" /> Gemini 2.0 Virality Scoring
              </span>
              <span className="rounded-lg border border-red-500/20 bg-[#0E111A] px-3 py-1.5 text-slate-300 flex items-center gap-1.5 shadow-sm">
                <Film className="h-3.5 w-3.5 text-red-400" /> Hardware NVENC Render
              </span>
            </div>
          </div>

          {/* Right Hero Column: Coherent 3D Julius Studio Mockup */}
          <div id="preview" className="lg:col-span-5 relative flex justify-center">
            {/* Glowing backdrop halo echoing the logo lighting */}
            <div className="absolute inset-0 bg-red-600/20 rounded-3xl blur-[90px] pointer-events-none" />

            <div className="relative w-full rounded-2xl border border-red-500/30 bg-[#0A0C14]/95 p-5 shadow-2xl shadow-red-950/60 backdrop-blur-xl">
              {/* Top Studio Bar with New 3D Emblem */}
              <div className="flex items-center justify-between border-b border-red-500/15 pb-3.5 mb-4">
                <div className="flex items-center gap-2.5">
                  <div className="h-7 w-7 rounded-lg bg-black border border-red-500/30 flex items-center justify-center p-0.5 overflow-hidden shadow-sm">
                    <img
                      src="/julius-emblem-square.png"
                      alt="Julius Emblem"
                      className="h-full w-full object-contain"
                    />
                  </div>
                  <div className="flex flex-col">
                    <span className="text-xs font-black tracking-wider uppercase text-white font-sans">
                      Julius Studio
                    </span>
                    <span className="text-[9px] text-[#64748B] font-mono">
                      v2.0 • Hardware Accel
                    </span>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <span className="flex h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
                  <span className="text-[10px] text-red-400 font-semibold px-2 py-0.5 rounded-full bg-red-500/10 border border-red-500/20">
                    Live Engine
                  </span>
                </div>
              </div>

              {/* Main Visual Showcase: 9:16 Vertical Video Frame with Dynamic Captions */}
              <div className="relative rounded-xl border border-red-500/30 bg-black overflow-hidden shadow-xl aspect-[9/14] max-h-[380px] w-full flex flex-col justify-between p-4 group">
                {/* Background image preview */}
                <img
                  src="https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&w=600&q=80"
                  alt="Short preview"
                  className="absolute inset-0 h-full w-full object-cover brightness-[0.70] group-hover:scale-105 transition-transform duration-700"
                />

                {/* Top overlay: Virality Score Gauge */}
                <div className="relative z-10 flex items-center justify-between">
                  <div className="inline-flex items-center gap-1.5 rounded-full bg-black/70 backdrop-blur-md border border-red-500/40 px-2.5 py-1 shadow-lg">
                    <TrendingUp className="h-3 w-3 text-red-400" />
                    <span className="text-[10px] font-bold text-white">
                      Virality: <span className="text-red-400">9.8/10</span>
                    </span>
                  </div>
                  <div className="rounded-md bg-black/70 px-2 py-0.5 text-[9px] font-mono text-slate-300 border border-white/10">
                    9:16 HD
                  </div>
                </div>

                {/* Center Animated Kinetic Play button */}
                <div className="relative z-10 flex items-center justify-center my-auto">
                  <div className="h-12 w-12 rounded-full bg-gradient-to-tr from-red-600 to-rose-500 flex items-center justify-center shadow-lg shadow-red-950/80 border border-red-400/40 group-hover:scale-110 transition-transform duration-300">
                    <Play className="h-5 w-5 fill-white text-white ml-0.5" />
                  </div>
                </div>

                {/* Bottom Overlay: Animated Subtitle Karaoke Box */}
                <div className="relative z-10 space-y-2">
                  <div className="rounded-lg bg-black/85 backdrop-blur-md border border-red-500/30 p-2.5 text-center shadow-lg">
                    <div className="text-[11px] font-extrabold uppercase tracking-wide leading-tight text-white drop-shadow">
                      &quot;AI WON&apos;T REPLACE YOU —{" "}
                      <span className="text-red-400 bg-red-950/50 px-1 rounded border border-red-500/30">
                        THE PERSON USING IT
                      </span>{" "}
                      WILL&quot;
                    </div>
                    <div className="mt-1 flex items-center justify-center gap-1 text-[9px] text-[#94A3B8]">
                      <span>Hindi POV</span> • <span>English Subtitles</span>
                    </div>
                  </div>

                  {/* Audio scrubber wave representation */}
                  <div className="flex items-center gap-1 px-1">
                    <div className="h-1.5 w-full bg-slate-800 rounded-full overflow-hidden flex">
                      <div className="h-full w-2/3 bg-gradient-to-r from-red-500 to-rose-500" />
                    </div>
                    <span className="text-[9px] font-mono text-slate-400">0:45</span>
                  </div>
                </div>
              </div>

              {/* Pipeline Status Footnote */}
              <div className="mt-3.5 pt-3 border-t border-[#1A1F2E] flex items-center justify-between text-[11px] text-[#94A3B8]">
                <span className="truncate">Autonomous Ingest ➔ Render</span>
                <span className="text-emerald-400 font-medium">Ready in ~60s</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Pipeline Stages Section */}
      <section id="pipeline" className="relative z-10 max-w-7xl mx-auto px-6 sm:px-12 py-12 w-full border-t border-red-500/10">
        <div className="text-center max-w-2xl mx-auto mb-12 space-y-3">
          <div className="inline-flex items-center gap-2 text-xs font-bold tracking-widest text-red-400 uppercase">
            <span className="h-1.5 w-1.5 rounded-full bg-red-500" />
            AUTOMATED 5-STEP PIPELINE
          </div>
          <h2 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
            From Raw Video to Viral Vertical Shorts
          </h2>
          <p className="text-xs sm:text-sm text-[#94A3B8]">
            Every stage is powered by dedicated asynchronous background workers and hardware acceleration.
          </p>
        </div>

        {/* 5-Step Pipeline Grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
          {[
            {
              step: "01",
              title: "Media Ingest",
              desc: "Instant download via yt-dlp & 16kHz audio separation",
              tag: "Network I/O",
            },
            {
              step: "02",
              title: "Whisper Turbo",
              desc: "Word-level timestamps & bilingual speech-to-text",
              tag: "GPU CUDA",
            },
            {
              step: "03",
              title: "Virality Intelligence",
              desc: "LLMs identify emotional peaks, hooks & curiosity gaps",
              tag: "Gemini 2.0",
            },
            {
              step: "04",
              title: "Subtitles & Framing",
              desc: "Karaoke word-by-word highlight & 9:16 vertical crop",
              tag: "ASS Engine",
            },
            {
              step: "05",
              title: "NVENC Encoding",
              desc: "Hardware video rendering & instant MP4 stream",
              tag: "H.264 / AAC",
            },
          ].map((item) => (
            <div
              key={item.step}
              className="rounded-xl border border-red-500/15 bg-[#0C0E16]/80 p-4 space-y-2 hover:border-red-500/40 hover:bg-[#111420] transition-all duration-200 group"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-mono font-bold text-red-500 group-hover:text-red-400">
                  {item.step}
                </span>
                <span className="text-[9px] font-mono px-1.5 py-0.5 rounded bg-red-500/10 text-red-300 border border-red-500/20">
                  {item.tag}
                </span>
              </div>
              <h3 className="text-sm font-bold text-white group-hover:text-red-100">
                {item.title}
              </h3>
              <p className="text-xs text-[#94A3B8] leading-relaxed">
                {item.desc}
              </p>
            </div>
          ))}
        </div>
      </section>

      {/* Feature Highlights Grid */}
      <section
        id="features"
        className="relative z-10 max-w-7xl mx-auto px-6 sm:px-12 py-16 w-full border-t border-red-500/10"
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
          <div className="rounded-2xl border border-red-500/20 bg-[#0B0D15]/85 p-6 space-y-3 hover:border-red-500/40 hover:shadow-[0_0_25px_rgba(239,68,68,0.15)] transition-all duration-300">
            <div className="h-10 w-10 rounded-xl bg-red-500/10 text-red-400 flex items-center justify-center border border-red-500/20">
              <Zap className="h-5 w-5" />
            </div>
            <h3 className="text-base font-bold text-white">Fully Autonomous</h3>
            <p className="text-xs text-[#94A3B8] leading-relaxed">
              Paste a link, select how many clips you need, and walk away. No timeline scrubbing or manual editing needed.
            </p>
          </div>

          <div className="rounded-2xl border border-red-500/20 bg-[#0B0D15]/85 p-6 space-y-3 hover:border-red-500/40 hover:shadow-[0_0_25px_rgba(239,68,68,0.15)] transition-all duration-300">
            <div className="h-10 w-10 rounded-xl bg-red-500/10 text-red-400 flex items-center justify-center border border-red-500/20">
              <Target className="h-5 w-5" />
            </div>
            <h3 className="text-base font-bold text-white">Smart Virality Scoring</h3>
            <p className="text-xs text-[#94A3B8] leading-relaxed">
              State-of-the-art LLMs inspect transcripts for storytelling hooks, humor, and curiosity gaps to rank virality from 1-10.
            </p>
          </div>

          <div className="rounded-2xl border border-red-500/20 bg-[#0B0D15]/85 p-6 space-y-3 hover:border-red-500/40 hover:shadow-[0_0_25px_rgba(239,68,68,0.15)] transition-all duration-300">
            <div className="h-10 w-10 rounded-xl bg-red-500/10 text-red-400 flex items-center justify-center border border-red-500/20">
              <MessageSquare className="h-5 w-5" />
            </div>
            <h3 className="text-base font-bold text-white">Bilingual POV Hooks</h3>
            <p className="text-xs text-[#94A3B8] leading-relaxed">
              Generate native Hindi or English POV titles and animated karaoke captions that keep viewers glued to the screen.
            </p>
          </div>

          <div className="rounded-2xl border border-red-500/20 bg-[#0B0D15]/85 p-6 space-y-3 hover:border-red-500/40 hover:shadow-[0_0_25px_rgba(239,68,68,0.15)] transition-all duration-300">
            <div className="h-10 w-10 rounded-xl bg-red-500/10 text-red-400 flex items-center justify-center border border-red-500/20">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <h3 className="text-base font-bold text-white">Isolated & Private</h3>
            <p className="text-xs text-[#94A3B8] leading-relaxed">
              Each user’s video jobs, transcripts, and renders are cryptographically separated and rendered on dedicated hardware.
            </p>
          </div>
        </div>
      </section>

      {/* Climax CTA Banner */}
      <section className="relative z-10 max-w-7xl mx-auto px-6 sm:px-12 py-16 w-full">
        <div className="relative rounded-3xl border border-red-500/30 bg-gradient-to-r from-red-950/40 via-[#0E111A] to-red-950/40 p-8 sm:p-12 text-center overflow-hidden shadow-2xl shadow-red-950/50">
          <div className="absolute inset-0 bg-red-600/10 blur-[100px] pointer-events-none" />

          <div className="relative z-10 max-w-2xl mx-auto space-y-6">
            <div className="inline-flex items-center gap-2 rounded-full border border-red-500/30 bg-red-500/10 px-3 py-1 text-xs font-semibold text-red-300">
              <span>Ready to scale your content?</span>
            </div>
            <h2 className="text-3xl sm:text-4xl font-black text-white tracking-tight">
              Start Generating Ready-to-Post Shorts in Seconds
            </h2>
            <p className="text-sm text-[#94A3B8] max-w-lg mx-auto">
              No credit card, no complex installation. Log in with your Google account to launch your first clipping job.
            </p>
            <div>
              <button
                onClick={handleGoogleLogin}
                className="inline-flex items-center gap-3 rounded-full bg-gradient-to-r from-red-600 to-rose-600 px-8 py-4 text-base font-bold text-white shadow-xl shadow-red-950/60 hover:from-red-500 hover:to-rose-500 active:scale-95 transition-all duration-200 cursor-pointer border border-red-500/40 group"
              >
                <span>Continue with Google</span>
                <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" />
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="relative z-10 border-t border-red-500/10 py-8 text-center text-xs text-[#64748B]">
        <div className="max-w-7xl mx-auto px-6 flex flex-col sm:flex-row items-center justify-between gap-4">
          <Logo size="sm" href="/" />
          <p>© 2026 Julius AI Video Engine. All rights reserved.</p>
          <div className="flex items-center gap-6">
            <a href="#features" className="hover:text-white transition-colors">
              Features
            </a>
            <a href="#pipeline" className="hover:text-white transition-colors">
              Engine
            </a>
            <Link href="/signin" className="hover:text-white transition-colors">
              Sign In
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
