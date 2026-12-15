"use client";

import { useCallback, useSyncExternalStore } from "react";

/**
 * The guided tour: a short path over the real screens and rules, for a judge with little time.
 * It is not a second app. Each step names the demo account, the page and what to notice, and may
 * offer one sentence to type. The AI steps use whatever is running: prepared replies in the offline
 * demonstration, which the header already says.
 */
export type TourStep = {
  who: string;
  path: string;
  title: string;
  notice: string;
  /** Where the sentence goes (see lib/draft.ts) and what it is. */
  type?: { key: string; text: string };
};

export const TOUR: TourStep[] = [
  {
    who: "rafiq",
    path: "/",
    title: "Who is away, and what needs a decision",
    notice:
      "Every leave sits on one timeline with today marked. The box on the left lists what waits for this manager. All names are synthetic.",
  },
  {
    who: "nusrat",
    path: "/leaves/leave-nusrat?stage=map",
    title: "An interview finds the work nobody wrote down",
    notice:
      "Press Start the interview, then send the sentence. Each duty Shetu finds keeps its evidence: her own words, the job description, or a question she must confirm. Confirm the duties.",
    type: {
      key: "interview.leave-nusrat.nusrat",
      text: "protimash er 10 tarikh er age Donor A er expense reconcile kori",
    },
  },
  {
    who: "rafiq",
    path: "/leaves/leave-nusrat?stage=cover",
    title: "A cover plan that overloads a colleague",
    notice:
      "Press Propose cover. Karim Hossain is asked for more hours than he has, so rule R4 fails and approval stays locked. Set his hours to 8 and move the donor reconciliation to Tanvir.",
  },
  {
    who: "farzana",
    path: "/leaves/leave-nusrat?stage=cover",
    title: "The person who made the plan cannot approve it",
    notice:
      "Rafiq prepared this plan, so rule R12 stops him approving it. HR approves instead, and the approval goes into the audit log.",
  },
  {
    who: "rafiq",
    path: "/leaves/leave-farhana?stage=during",
    title: "An answer with its sources, or a refusal",
    notice:
      "Ask the handover while Farhana is away. The answer cites where it came from. Then ask what the office wifi password is: it is not in the handover, so Shetu says so.",
    type: { key: "ask.leave-farhana", text: "When is the monthly payroll run?" },
  },
  {
    who: "rafiq",
    path: "/leaves/leave-farhana?stage=during",
    title: "A change is reported, checked and decided by a person",
    notice:
      "Report this change. The card shows which duty it touches and what approving does. Approve it, then open the Audit log to see who decided and when.",
    type: {
      key: "change.leave-farhana",
      text: "Bank reconciliation, operating account: it is now done in the new bank portal.",
    },
  },
  {
    who: "rafiq",
    path: "/leaves/leave-nusrat?stage=return",
    title: "Return Guard: a duty moved for good without her agreement",
    notice:
      "Press Jump to the return day (demo). One duty stayed with Karim and nobody asked Nusrat. The leave cannot close until she decides.",
  },
  {
    who: "nusrat",
    path: "/leaves/leave-nusrat?stage=return",
    title: "Her decision resolves it",
    notice:
      "Press Explain to read what changed in Bangla and English, then Return it to me. The Return Guard clears. Rafiq can now close the leave.",
  },
];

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

function write(value: string | null) {
  memory = value;
  try {
    if (value === null) window.sessionStorage.removeItem(KEY);
    else window.sessionStorage.setItem(KEY, value);
  } catch {
    /* storage blocked: the in-memory value still works for this tab */
  }
  listeners.forEach((l) => l());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** The step the tour is on, or null when it is not running. Kept for this tab only. */
export function useTour() {
  const raw = useSyncExternalStore(subscribe, read, () => null);
  const n = raw === null ? NaN : Number(raw);
  const step = Number.isInteger(n) && n >= 0 && n < TOUR.length ? n : null;
  const set = useCallback((next: number | null) => write(next === null ? null : String(next)), []);
  return { step, set };
}
