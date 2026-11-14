import type { Metadata } from "next";
import { QueryProvider } from "@/components/providers/query-provider";
import { Toaster } from "@/components/ui/toaster";
import "./globals.css";

export const metadata: Metadata = {
  title: "Julius — Autonomous AI Video Automation Platform",
  description:
    "Transform long-form videos into viral, high-engagement short-form vertical clips with multilingual transcription and animated subtitles.",
  icons: {
    icon: "/icon-192.png",
    shortcut: "/icon-32.png",
    apple: "/apple-icon.png",
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark h-full antialiased">
      <body className="min-h-full flex flex-col bg-[#0A0D14] text-[#F8FAFC]">
        <QueryProvider>
          {children}
          <Toaster />
        </QueryProvider>
      </body>
    </html>
  );
}
