"use client";

import { useQuery } from "@tanstack/react-query";

import { api, unwrap } from "@/lib/api/client";
import type { AiMode } from "@/lib/tour-guide";
import { useStatus } from "@/lib/status";

/**
 * Which AI the app is using: recorded replies (the offline demonstration, SHETU_AI_PROVIDER=replay)
 * or a live model. "unknown" only while the first health check is on its way.
 */
export function useAiMode(): AiMode {
  const { ai } = useStatus();
  const health = useQuery({
    queryKey: ["health"],
    queryFn: () => unwrap(api.GET("/healthz")),
    staleTime: Infinity,
  });
  const name = (ai ?? "").split("; ")[0];
  if (health.data?.ai_provider === "replay" || name === "replay") return "prepared";
  return health.data ? "live" : "unknown";
}
