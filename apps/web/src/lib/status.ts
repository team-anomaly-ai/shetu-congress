"use client";

import { useSyncExternalStore } from "react";

/** Two facts about the connection that any screen may show: whether a read is taking long, and who
 * wrote the last AI reply (the X-Shetu-AI header). */
type Status = { slow: number; ai: string | null };

const EMPTY: Status = { slow: 0, ai: null };
let current: Status = EMPTY;
const listeners = new Set<() => void>();

function set(next: Partial<Status>) {
  current = { ...current, ...next };
  listeners.forEach((l) => l());
}

export const slowStarted = () => set({ slow: current.slow + 1 });
export const slowEnded = () => set({ slow: Math.max(0, current.slow - 1) });
export const answeredBy = (ai: string) => set({ ai });

export function useStatus(): Status {
  return useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    () => current,
    () => EMPTY,
  );
}
