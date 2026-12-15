"use client";

import { Loader2 } from "lucide-react";

import { useAiMode } from "@/lib/ai-mode";
import { useStatus } from "@/lib/status";

const NAMES: Record<string, string> = {
  groq: "Groq",
  gemini: "Gemini",
  anthropic: "Claude",
  openrouter: "OpenRouter",
  local: "a local model",
};

/** Shown while a page is waiting on the server, so a sleeping demo does not look broken. */
export function ServerStatus() {
  const { slow } = useStatus();
  if (!slow) return null;
  return (
    <p
      role="status"
      className="fixed inset-x-3 bottom-3 z-50 mx-auto flex max-w-md items-start gap-2.5 rounded-lg border border-line-strong bg-panel px-4 py-3 text-[13px] text-ink-2 shadow-lg"
    >
      <Loader2 className="mt-0.5 size-4 shrink-0 animate-spin text-crimson" aria-hidden />
      Starting the server. The demo sleeps when nobody uses it, so this can take a minute.
    </p>
  );
}

/** Says when replies were prepared in advance, and which model wrote the last live one. */
export function AiSource() {
  const { ai } = useStatus();
  const mode = useAiMode();
  const [name, backup] = (ai ?? "").split("; ");
  if (mode === "prepared")
    return <span className="text-xs font-semibold text-gold-ink">Prepared replies, not live AI</span>;
  if (!name) return null;
  return (
    <span className="text-xs text-muted-foreground">
      Last AI reply: {NAMES[name] ?? name}
      {backup ? " (backup)" : ""}
    </span>
  );
}
