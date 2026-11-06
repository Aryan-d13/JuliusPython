import Link from "next/link";
import {
  Video,
  Sparkles,
  ArrowRight,
  Zap,
  Subtitles,
  Flame,
  CheckCircle2,
} from "lucide-react";
import { Button } from "@/components/ui/button";

export default function LandingPage() {
  return (
    <div className="relative min-h-screen bg-[#0A0D14] text-[#F8FAFC] flex flex-col justify-between overflow-hidden">
      {/* Ambient gradient lights */}
      <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[800px] h-[500px] bg-indigo-600/10 rounded-full blur-[140px] pointer-events-none" />

      {/* Top Header */}
      <header className="relative z-10 flex h-20 items-center justify-between px-6 sm:px-12 max-w-7xl w-full mx-auto">
        <div className="flex items-center gap-2.5">
          <div className="h-10 w-10 rounded-xl bg-gradient-to-tr from-indigo-600 to-violet-500 flex items-center justify-center shadow-lg shadow-indigo-500/20">
            <Video className="h-5 w-5 text-white" />
          </div>
          <span className="font-bold text-lg text-white">Julius</span>
          <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-indigo-500/10 text-indigo-400 border border-indigo-500/20">
            AI Video
          </span>
        </div>

        <div className="flex items-center gap-3">
          <Link href="/signin">
            <Button variant="ghost" size="sm">
              Sign In
            </Button>
          </Link>
          <Link href="/signup">
            <Button size="sm" className="gap-1.5 shadow-md shadow-indigo-500/20">
              <span>Get Started</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Button>
          </Link>
        </div>
      </header>

      {/* Hero Section */}
      <main className="relative z-10 max-w-4xl mx-auto px-6 py-20 text-center flex-1 flex flex-col items-center justify-center">
        <div className="inline-flex items-center gap-2 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-3.5 py-1 text-xs font-medium text-indigo-300 mb-6">
          <Sparkles className="h-3.5 w-3.5 text-indigo-400" />
          <span>Whisper Turbo + Gemini 2.0 Flash + FFmpeg NVENC</span>
        </div>

        <h1 className="text-4xl sm:text-6xl font-extrabold tracking-tight text-white leading-tight">
          Autonomous AI Video{" "}
          <span className="bg-gradient-to-r from-indigo-400 via-violet-300 to-purple-400 bg-clip-text text-transparent">
            Clipping & Virality Engine
          </span>
        </h1>

        <p className="mt-6 text-base sm:text-lg text-[#94A3B8] max-w-2xl leading-relaxed">
          Transform long YouTube videos and raw footage into high-converting 9:16 vertical shorts with automated transcription, LLM hook detection, and dynamic animated subtitles.
        </p>

        <div className="mt-8 flex flex-col sm:flex-row items-center gap-3 w-full sm:w-auto">
          <Link href="/signup" className="w-full sm:w-auto">
            <Button size="lg" className="w-full sm:w-auto gap-2 font-semibold shadow-xl shadow-indigo-500/25">
              <span>Launch Your Workspace</span>
              <ArrowRight className="h-4 w-4" />
            </Button>
          </Link>
          <Link href="/signin" className="w-full sm:w-auto">
            <Button size="lg" variant="secondary" className="w-full sm:w-auto">
              Sign In to Existing Account
            </Button>
          </Link>
        </div>

        {/* Feature Grid */}
        <div className="mt-20 grid grid-cols-1 sm:grid-cols-3 gap-6 text-left w-full">
          <div className="rounded-2xl border border-[#1E2638] bg-[#0F131D]/80 p-6 backdrop-blur-sm">
            <div className="h-10 w-10 rounded-xl bg-indigo-500/10 text-indigo-400 flex items-center justify-center mb-4">
              <Zap className="h-5 w-5" />
            </div>
            <h3 className="text-sm font-bold text-white">Whisper Turbo Accuracy</h3>
            <p className="mt-1.5 text-xs text-[#94A3B8] leading-relaxed">
              Full multilingual speech-to-text supporting Hindi, English, and Hinglish with millisecond word-level alignments.
            </p>
          </div>

          <div className="rounded-2xl border border-[#1E2638] bg-[#0F131D]/80 p-6 backdrop-blur-sm">
            <div className="h-10 w-10 rounded-xl bg-purple-500/10 text-purple-400 flex items-center justify-center mb-4">
              <Flame className="h-5 w-5" />
            </div>
            <h3 className="text-sm font-bold text-white">Gemini Hook Scoring</h3>
            <p className="mt-1.5 text-xs text-[#94A3B8] leading-relaxed">
              Context-aware LLM analysis ranks video segments by viral potential, narrative hook strength, and emotional retention.
            </p>
          </div>

          <div className="rounded-2xl border border-[#1E2638] bg-[#0F131D]/80 p-6 backdrop-blur-sm">
            <div className="h-10 w-10 rounded-xl bg-emerald-500/10 text-emerald-400 flex items-center justify-center mb-4">
              <Subtitles className="h-5 w-5" />
            </div>
            <h3 className="text-sm font-bold text-white">Dynamic Animated Subtitles</h3>
            <p className="mt-1.5 text-xs text-[#94A3B8] leading-relaxed">
              Word-by-word karaoke highlighting burned directly into 1080×1920 vertical videos with hardware-accelerated NVENC encoding.
            </p>
          </div>
        </div>
      </main>

      {/* Footer */}
      <footer className="relative z-10 border-t border-[#1E2638] py-8 text-center text-xs text-[#64748B]">
        <p>&copy; 2026 Julius Video Automation. Production Next.js SaaS Interface.</p>
      </footer>
    </div>
  );
}
