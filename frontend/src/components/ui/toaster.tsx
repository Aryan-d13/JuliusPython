"use client";

import { useToastStore } from "@/stores/use-toast";
import { CheckCircle2, AlertCircle, Info, X } from "lucide-react";
import { cn } from "@/lib/utils";

export function Toaster() {
  const { toasts, removeToast } = useToastStore();

  if (toasts.length === 0) return null;

  return (
    <div className="fixed bottom-4 right-4 z-50 flex flex-col space-y-2 max-w-sm w-full pointer-events-none">
      {toasts.map((t) => {
        const isSuccess = t.type === "success";
        const isError = t.type === "error";

        return (
          <div
            key={t.id}
            className={cn(
              "pointer-events-auto flex items-start gap-3 rounded-xl border p-4 shadow-xl transition-all duration-200 animate-in slide-in-from-bottom-5",
              isSuccess && "bg-[#0E1B18] border-emerald-500/30 text-emerald-200",
              isError && "bg-[#1E1114] border-red-500/30 text-red-200",
              !isSuccess && !isError && "bg-[#131926] border-[#243047] text-[#F8FAFC]"
            )}
          >
            {isSuccess && <CheckCircle2 className="h-5 w-5 text-emerald-400 shrink-0 mt-0.5" />}
            {isError && <AlertCircle className="h-5 w-5 text-red-400 shrink-0 mt-0.5" />}
            {!isSuccess && !isError && <Info className="h-5 w-5 text-indigo-400 shrink-0 mt-0.5" />}

            <div className="flex-1 text-sm">
              <p className="font-semibold">{t.title}</p>
              {t.description && (
                <p className="mt-1 text-xs opacity-80 leading-relaxed">{t.description}</p>
              )}
            </div>

            <button
              onClick={() => removeToast(t.id)}
              className="text-gray-400 hover:text-white transition-colors"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        );
      })}
    </div>
  );
}

