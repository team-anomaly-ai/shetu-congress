"use client";

import { useCallback, useSyncExternalStore } from "react";

/**
 * Practice on shared data: a short path over the real screens and rules. The guided tour at
 * /tour is the separate simulation. This one never changes or resets data by itself. Each step names the demo
 * account, the page and what to notice. What it says is worked out from the leave as it is now
 * (lib/tour-guide.ts), because an earlier visitor may already have done part of it.
 *
 * Some steps can use more than one synthetic leave. `leaves` lists them in order of preference:
 * the tour opens the first that still has something to do, and keeps it for the steps of the same
 * `group` so the story stays on one leave.
 */
export type Who = "rafiq" | "farzana" | "nusrat" | "employee";
export type TourStage = "map" | "cover" | "during" | "return";
export type TourGroup = "cover" | "return";

export type TourStep = {
  /** The demo account that acts. "employee" is the employee of the leave the step uses. */
  who: Who;
  /** The tab of the leave to open; no stage means the overview. */
  stage?: TourStage;
  title: string;
  /** Introduction on the overview. Other steps use the actual leave. */
  notice?: string;
  leaves: string[];
  group?: TourGroup;
  /** Where the sample sentence goes (see lib/draft.ts), by leave. */
  draft?: (leave: string) => string;
};

export const TOUR: TourStep[] = [
  {
    who: "rafiq",
    title: "See who needs help",
    notice:
      "Start with “Needs your attention”. Follow Nusrat before leave and Farhana during leave. Next step switches demo accounts without completing tasks. Actions on the page affect shared demo data.",
    leaves: [],
  },
  {
    who: "nusrat",
    stage: "map",
    title: "Find work missing from the job description",
    leaves: ["leave-nusrat"],
    draft: (leave) => `interview.${leave}.${EMPLOYEE_OF[leave] ?? "nusrat"}`,
  },
  {
    who: "rafiq",
    stage: "cover",
    title: "Check who has time to help",
    leaves: ["leave-nusrat", "leave-mahmud"],
    group: "cover",
  },
  {
    who: "farzana",
    stage: "cover",
    title: "Review the plan as HR",
    leaves: ["leave-nusrat", "leave-mahmud"],
    group: "cover",
  },
  {
    who: "rafiq",
    stage: "during",
    title: "Ask a question without calling Farhana",
    leaves: ["leave-farhana"],
    draft: (leave) => `ask.${leave}`,
  },
  {
    who: "rafiq",
    stage: "during",
    title: "Review a change to Farhana’s work",
    leaves: ["leave-farhana"],
    draft: (leave) => `change.${leave}`,
  },
  {
    who: "rafiq",
    stage: "return",
    title: "Check what changed during leave",
    leaves: ["leave-nusrat", "leave-farhana"],
    group: "return",
  },
  {
    who: "employee",
    stage: "return",
    title: "Choose what comes back",
    leaves: ["leave-nusrat", "leave-farhana"],
    group: "return",
  },
];

/** Who the employee of each synthetic leave is, for signing in before the leave has loaded. */
export const EMPLOYEE_OF: Record<string, string> = {
  "leave-nusrat": "nusrat",
  "leave-farhana": "farhana",
  "leave-mahmud": "mahmud",
};

export function actorFor(step: TourStep, leave: string | undefined): string {
  if (step.who !== "employee") return step.who;
  return (leave && EMPLOYEE_OF[leave]) || "nusrat";
}

export function pathFor(step: TourStep, leave: string | undefined): string {
  if (!step.stage || !leave) return "/";
  return `/leaves/${leave}?stage=${step.stage}`;
}

/** The leave the tour would open for a step before anything is known: the pinned one, else the first. */
export function defaultLeave(step: TourStep, pins: Pins): string | undefined {
  return (step.group && pins[step.group]) || step.leaves[0];
}

// --- what the tour remembers, for this browser tab only -------------------------------------

export type Pins = Partial<Record<TourGroup, string>>;
type Saved = { step: number; pins: Pins };

const KEY = "shetu.tour";
const listeners = new Set<() => void>();
let memory: string | null = null;

function read(): string | null {
  try {
    return window.sessionStorage.getItem(KEY) ?? memory;
  } catch {
    return memory;
  }
}

function write(value: Saved | null) {
  memory = value === null ? null : JSON.stringify(value);
  try {
    if (memory === null) window.sessionStorage.removeItem(KEY);
    else window.sessionStorage.setItem(KEY, memory);
  } catch {
    /* storage blocked: the in-memory value still works for this tab */
  }
  listeners.forEach((l) => l());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

function parse(raw: string | null): Saved | null {
  if (raw === null) return null;
  try {
    const v = JSON.parse(raw) as Partial<Saved> | number;
    // An older tab may hold just the step number.
    const step = typeof v === "number" ? v : v.step;
    const pins = typeof v === "number" ? {} : (v.pins ?? {});
    if (typeof step === "number" && Number.isInteger(step) && step >= 0 && step < TOUR.length)
      return { step, pins };
  } catch {
    /* fall through */
  }
  return null;
}

/** The step the tour is on, or null when it is not running, and the leaves chosen so far. */
export function useTour() {
  const raw = useSyncExternalStore(subscribe, read, () => null);
  const saved = parse(raw);
  const step = saved?.step ?? null;
  const pins = saved?.pins ?? {};
  /**
   * Moves to a step and returns the leaves still chosen. Going to the first step of a group, or
   * earlier, forgets that group's leave so it is chosen again from what the leaves look like then.
   */
  const set = useCallback((next: number | null): Pins => {
    if (next === null) {
      write(null);
      return {};
    }
    const now = parse(read());
    const kept: Pins = { ...(now?.pins ?? {}) };
    for (const g of ["cover", "return"] as const) {
      const firstOfGroup = TOUR.findIndex((s) => s.group === g);
      if (next <= firstOfGroup) delete kept[g];
    }
    write({ step: next, pins: kept });
    return kept;
  }, []);
  const pin = useCallback((group: TourGroup, leave: string) => {
    const now = parse(read());
    if (!now || now.pins[group] === leave) return;
    write({ step: now.step, pins: { ...now.pins, [group]: leave } });
  }, []);
  return { step, pins, set, pin };
}
