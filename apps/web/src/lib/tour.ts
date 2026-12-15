"use client";

import { useCallback, useSyncExternalStore } from "react";

/**
 * The quick guided tour: a short path over the real screens and rules, for a judge with little
 * time. It is not a second app, and it never changes or resets data. Each step names the demo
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
  /** Used while the leave is still loading or cannot be read by this account. */
  notice: string;
  leaves: string[];
  group?: TourGroup;
  /** Where the sample sentence goes (see lib/draft.ts), by leave. */
  draft?: (leave: string) => string;
};

export const TOUR: TourStep[] = [
  {
    who: "rafiq",
    title: "Who is away, and what needs a decision",
    notice:
      "Every leave sits on one timeline with today marked. The box on the left lists what waits for this manager. All names are synthetic.",
    leaves: [],
  },
  {
    who: "nusrat",
    stage: "map",
    title: "An interview finds the work nobody wrote down",
    notice:
      "Press Start the interview, then send the sentence. Each duty Shetu finds keeps its evidence. Confirm the duties.",
    leaves: ["leave-nusrat"],
    draft: (leave) => `interview.${leave}.${EMPLOYEE_OF[leave] ?? "nusrat"}`,
  },
  {
    who: "rafiq",
    stage: "cover",
    title: "A cover plan that overloads a colleague",
    notice: "Press Propose cover, then read which rules fail and why approval stays locked.",
    leaves: ["leave-nusrat", "leave-mahmud"],
    group: "cover",
  },
  {
    who: "farzana",
    stage: "cover",
    title: "The person who made the plan cannot approve it",
    notice:
      "The manager prepared this plan, so rule R12 stops them approving it. HR approves instead, and the approval goes into the audit log.",
    leaves: ["leave-nusrat", "leave-mahmud"],
    group: "cover",
  },
  {
    who: "rafiq",
    stage: "during",
    title: "An answer with its sources, or a refusal",
    notice: "Ask the handover while the employee is away. The answer cites where it came from.",
    leaves: ["leave-farhana"],
    draft: (leave) => `ask.${leave}`,
  },
  {
    who: "rafiq",
    stage: "during",
    title: "A change is reported, checked and decided by a person",
    notice:
      "Report a change. The card shows which duty it touches and what approving does. Decide it, then open the Audit log.",
    leaves: ["leave-farhana"],
    draft: (leave) => `change.${leave}`,
  },
  {
    who: "rafiq",
    stage: "return",
    title: "Return Guard: a duty moved for good without the employee's agreement",
    notice:
      "Press Jump to the return day (demo). One duty stays with a colleague and nobody asked the employee. The leave cannot close until they decide.",
    leaves: ["leave-nusrat", "leave-farhana"],
    group: "return",
  },
  {
    who: "employee",
    stage: "return",
    title: "The employee's decision resolves it",
    notice:
      "Press Explain to read what changed in Bangla and English, then Return it to me. The Return Guard clears. The manager can now close the leave.",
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
