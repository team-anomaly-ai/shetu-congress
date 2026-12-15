import type { ChangeRequest, LeaveDetail, ReturnView } from "@/lib/api/client";
import { RULE_NAME } from "@/lib/labels";
import { needsAnswer } from "@/lib/return-guard";

/**
 * What the guided tour says at each step, worked out from the leave as it is right now.
 *
 * The tour runs on shared synthetic leaves, so an earlier visitor may have done any part of it.
 * Nothing here changes data: it reads the leave and chooses the words (and, where a second leave
 * shows the same thing, which leave to open). It does not reset anything and it does not press
 * a button for the visitor. This file is plain TypeScript with no React so tests can run it
 * on every state a visitor can meet.
 */

/** Which AI is answering: recorded replies (the offline demonstration) or a live model. */
export type AiMode = "prepared" | "live" | "unknown";

export type TourFacts = {
  leave: LeaveDetail;
  changes?: ChangeRequest[];
  ret?: ReturnView;
};

/**
 * todo: do this now. waiting: an earlier step must come first. done: someone already did it.
 * gone: it can no longer be done on this leave (it has ended), so the record is shown instead.
 */
export type GuideState = "todo" | "waiting" | "done" | "gone";

export type Guide = {
  state: GuideState;
  text: string;
  /** A sentence worth typing now. Absent when the box is not the next thing to use. */
  type?: string;
  /** The step needs nothing, but the leave is still in play (a plan with nothing to fix). */
  live?: boolean;
};

/** Rules that make a cover plan unapprovable. Same set the stage list uses. */
const COVER_RULES = new Set(["R3", "R4", "R5", "R6", "R7", "R10"]);

const RANK: Record<GuideState, number> = { todo: 0, waiting: 1, done: 2, gone: 3 };

export const SAMPLE = {
  interview: "protimash er 10 tarikh er age Donor A er expense reconcile kori",
  ask: "When is the monthly payroll run?",
  change: "Bank reconciliation, operating account: it is now done in the new bank portal.",
} as const;

/** One line that says which AI the visitor is looking at. Shown for the whole tour. */
export function modeLine(mode: AiMode): string {
  if (mode === "prepared") return "Prepared replies: the AI answers are recorded, not live AI.";
  if (mode === "live")
    return "Live AI: a model answers now, so wording and proposals can differ from this text.";
  return "Checking which AI is running.";
}

export const planApproved = (l: LeaveDetail) =>
  l.assignments.length > 0 && l.assignments.every((a) => a.status === "approved");

const coverFailures = (l: LeaveDetail) => l.findings.filter((f) => !f.ok && COVER_RULES.has(f.rule));
const pendingSuggestions = (l: LeaveDetail) => {
  const r2 = l.findings.find((f) => f.rule === "R2");
  return r2 && !r2.ok ? r2.refs.length : 0;
};
const over = (l: LeaveDetail) => l.status === "closed" || (l.status === "returning" && l.ended);
const first = (l: LeaveDetail) => l.employee.name.split(" ")[0];
const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;
const list = (xs: string[]) =>
  xs.length < 3 ? xs.join(" and ") : `${xs.slice(0, -1).join(", ")} and ${xs.at(-1)}`;

/** What a failing cover plan needs, in the plan's own words. Works for any proposal. */
function whatFails(l: LeaveDetail): string {
  const fails = coverFailures(l);
  const said = fails.map((f) => `${f.rule} ${RULE_NAME[f.rule] ?? ""}: ${f.message}`.trim());
  return `${said.join(" ")} Fix what each rule names: raise a colleague's available hours, update an old answer, or give a duty to someone else.`;
}

/**
 * The recorded proposal (offline demonstration, Nusrat's leave) asks Karim for too many hours. Only
 * when the plan in front of the visitor is exactly that kind of failure do the words name Karim and
 * Tanvir; any other proposal gets the plain description above.
 */
function isRecordedCapacityFailure(l: LeaveDetail): boolean {
  const fails = coverFailures(l);
  return (
    fails.some((f) => f.rule === "R4") &&
    fails.every((f) => f.refs.length > 0 && f.refs.every((r) => r === "karim"))
  );
}

function interviewStep(l: LeaveDetail, mode: AiMode): Guide {
  const n = first(l);
  const pending = pendingSuggestions(l);
  if (l.status !== "planning" || (l.turns.length > 0 && pending === 0 && l.duties.length > 0)) {
    return {
      state: "done",
      text: `An earlier visitor already finished this interview. ${plural(l.duties.length, "duty is", "duties are")} mapped and each keeps its evidence. Open the Role Map and open a duty to see the quote or document behind it.`,
    };
  }
  if (l.turns.length === 0) {
    return {
      state: "todo",
      text:
        mode === "live"
          ? `Press Start the interview and describe the work in a sentence or two. A live model reads it, so the duties it finds will differ from run to run. Confirm each duty: only the employee confirms.`
          : `Press Start the interview, then send the sentence. The replies are recorded, so the duties are the same each time. Each duty keeps its evidence: the employee's own words, the job description, or a question to confirm. Confirm the duties.`,
      type: SAMPLE.interview,
    };
  }
  if (pending > 0) {
    return {
      state: "todo",
      text: `The interview for ${n} has already been started by another visitor. ${plural(pending, "duty waits", "duties wait")} for the employee's answer: confirm or reject each one. Each keeps its evidence.`,
    };
  }
  return {
    state: "todo",
    text: `The interview for ${n} is under way and has no duties yet. Send the next answer, or the sentence below, and confirm what it finds.`,
    type: SAMPLE.interview,
  };
}

function coverStep(l: LeaveDetail, mode: AiMode): Guide {
  const n = first(l);
  if (planApproved(l) || l.status !== "planning") {
    return {
      state: "done",
      text: `The cover plan for ${n} is already approved by an earlier visitor (${plural(l.assignments.length, "assignment", "assignments")}). Open the Cover plan to read each assignment and its reason.`,
    };
  }
  if (l.duties.length === 0 || pendingSuggestions(l) > 0) {
    return {
      state: "waiting",
      text: `${n}'s Role Map is not finished, so there is nothing to cover yet. Finish the interview (step 2) first.`,
    };
  }
  if (l.assignments.length === 0) {
    return {
      state: "todo",
      text:
        mode === "live"
          ? `Press Propose cover. A live model chooses a colleague for each duty, then the rules check the plan. What it proposes, and what fails, can differ from run to run: read the findings that appear.`
          : `Press Propose cover. The proposal is recorded, so it fails the same way each time. Read the findings that appear.`,
    };
  }
  const fails = coverFailures(l);
  if (fails.length === 0) {
    return {
      state: "done",
      text: `This proposal passes every cover rule, so there is nothing to fix. Go on to the approval.`,
      live: true,
    };
  }
  if (mode === "prepared" && isRecordedCapacityFailure(l)) {
    const kinds = fails.map((f) => f.rule);
    const hours = kinds.includes("R7");
    return {
      state: "todo",
      text: `Approval is locked. ${whatFails(l)} In the recorded plan: ${hours ? "set Karim Hossain's hours to 8, then " : ""}move the monthly donor reconciliation to Tanvir.`,
    };
  }
  return { state: "todo", text: `Approval is locked. ${whatFails(l)}` };
}

function approvalStep(l: LeaveDetail): Guide {
  const n = first(l);
  if (planApproved(l) || l.status !== "planning") {
    return {
      state: "done",
      text: `The cover plan for ${n} is already approved. The approval is in the audit log with who made it.`,
    };
  }
  if (l.assignments.length === 0) {
    return { state: "waiting", text: `There is no plan to approve yet. Propose cover first (step 3).` };
  }
  if (coverFailures(l).length > 0) {
    return {
      state: "waiting",
      text: `Approval stays locked while a cover rule fails. Fix the plan in step 3; the Approve button names the rule that still stops it.`,
    };
  }
  const maker = l.plan_maker?.name ?? "The person who prepared the plan";
  return {
    state: "todo",
    text: `${maker} prepared this plan, so rule R12 stops them approving it. A different person approves: HR does. Press Approve plan; the approval goes into the audit log.`,
  };
}

function askStep(l: LeaveDetail, mode: AiMode): Guide {
  const n = first(l);
  if (over(l)) {
    return {
      state: "gone",
      text: `${n}'s leave has ended, so Ask the handover is closed. The record stays: While ${n} was away lists every change and every question the handover could not answer.`,
    };
  }
  if (l.status === "planning") {
    return { state: "waiting", text: `${n}'s leave has not started, so there is no handover to ask yet.` };
  }
  return {
    state: "todo",
    text:
      mode === "live"
        ? `Ask the handover while ${n} is away. A live model answers only from the handover and cites where each part came from; if nothing supports an answer it must refuse. Then ask what the office wifi password is: it is not in the handover.`
        : `Ask the handover while ${n} is away. The answer is recorded for exactly this question and cites where it came from. Then ask what the office wifi password is: it is not in the handover, so Shetu says so without asking a model.`,
    type: SAMPLE.ask,
  };
}

function changeStep(l: LeaveDetail, changes: ChangeRequest[] | undefined, mode: AiMode): Guide {
  const n = first(l);
  if (over(l)) {
    const decided = (changes ?? []).filter((c) => c.status !== "proposed").length;
    return {
      state: "gone",
      text: `${n}'s leave has ended. ${decided ? `${plural(decided, "reported change was", "reported changes were")} decided during it: ` : ""}open While ${n} was away to read them, then the Audit log to see who decided each.`,
    };
  }
  if (l.status === "planning") {
    return { state: "waiting", text: `${n}'s leave has not started, so nothing can be reported yet.` };
  }
  const open = (changes ?? []).filter((c) => c.status === "proposed");
  if (open.length > 0) {
    return {
      state: "todo",
      text: `A change is already waiting from another visitor: "${open[0].raw_text}". The card shows which duty it touches and what approving does. Approve or reject it, then open the Audit log to see who decided and when.`,
    };
  }
  return {
    state: "todo",
    text:
      mode === "live"
        ? `Report the change below (or your own words). A live model reads it and links it to a duty; check that the card names the right one. The manager decides, then the Audit log shows who decided and when.`
        : `Report the change below. The reading is recorded for exactly this sentence. The card shows which duty it touches and what approving does. Decide it, then open the Audit log.`,
    type: SAMPLE.change,
  };
}

function guardStep(l: LeaveDetail, changes: ChangeRequest[] | undefined, ret: ReturnView | undefined): Guide {
  const n = first(l);
  if (l.status === "closed") {
    return {
      state: "done",
      text: `${n}'s leave is closed: its Return Guard was resolved by an earlier visitor. Open the Return check to read what was decided, and the Audit log for who decided it.`,
    };
  }
  if (l.status === "planning") {
    return {
      state: "waiting",
      text: `${n}'s leave is not running yet: approve the cover plan first (step 4).`,
    };
  }
  if (l.status === "active") {
    const open = (changes ?? []).filter((c) => c.status === "proposed").length;
    if (open > 0) {
      return {
        state: "waiting",
        text: `${plural(open, "reported change waits", "reported changes wait")} for a decision, and the demonstration jump refuses while one does. Decide it in During leave, then come back.`,
      };
    }
    return {
      state: "todo",
      text: `Press Jump to the return day (demo). The jump is scripted by code, not by AI, in both modes. It leaves one duty with a colleague without the employee's agreement, so the leave cannot close until ${n} decides.`,
    };
  }
  const waiting = (ret?.items ?? []).filter(needsAnswer);
  if (ret === undefined) return { state: "todo", text: `Open the Return check for ${n}.` };
  if (waiting.length === 0) {
    return {
      state: "done",
      text: `The Return Guard for ${n} is already clear: nothing is waiting for the employee's agreement. Read the Return check to see each duty then and now.`,
    };
  }
  return {
    state: "todo",
    text: `The Return Guard shows ${plural(waiting.length, "duty", "duties")} waiting for ${n}: ${list(waiting.map((i) => i.duty_title))}. Nothing moves for good without the employee's agreement (R8), so the leave cannot close. Read Then, Now and Held by.`,
  };
}

function decisionStep(l: LeaveDetail, ret: ReturnView | undefined, mode: AiMode): Guide {
  const n = first(l);
  if (l.status === "closed") {
    return {
      state: "done",
      text: `${n}'s leave is closed: the decision was made by an earlier visitor and the manager closed the leave.`,
    };
  }
  if (l.status !== "returning") {
    return { state: "waiting", text: `There is no Return Guard to answer yet. The previous step opens it.` };
  }
  const waiting = (ret?.items ?? []).filter(needsAnswer);
  if (ret !== undefined && waiting.length === 0) {
    return {
      state: "done",
      text: `The Return Guard is already clear, so there is nothing for the employee to decide. The manager can now close the leave.`,
    };
  }
  return {
    state: "todo",
    text:
      mode === "live"
        ? `Press Explain: a live model describes what changed in Bangla and English, so its wording will differ from run to run. Then press Return it to me, or agree that it stays. The Return Guard clears and the manager can close the leave.`
        : `Press Explain to read what changed in Bangla and English (the explanation is recorded). Then press Return it to me, or agree that it stays. The Return Guard clears and the manager can close the leave.`,
  };
}

/**
 * The words for one step of the tour on one leave, or undefined while the leave has not loaded.
 * Step numbers are zero-based and match TOUR in tour.ts.
 */
export function guideStepFor(n: number, facts: TourFacts | undefined, mode: AiMode): Guide | undefined {
  if (!facts) return undefined;
  const { leave, changes, ret } = facts;
  switch (n) {
    case 1:
      return interviewStep(leave, mode);
    case 2:
      return coverStep(leave, mode);
    case 3:
      return approvalStep(leave);
    case 4:
      return askStep(leave, mode);
    case 5:
      return changeStep(leave, changes, mode);
    case 6:
      return guardStep(leave, changes, ret);
    case 7:
      return decisionStep(leave, ret, mode);
    default:
      return undefined;
  }
}

/**
 * Which of a step's candidate leaves to use. The first one that still has something to do; failing
 * that, one that is waiting on an earlier step; then one already done; then one that has ended.
 * Leaves that could not be read are ignored, and with none readable the first candidate is used.
 */
export function pickLeaf(
  n: number,
  candidates: string[],
  facts: Record<string, TourFacts | undefined>,
  mode: AiMode,
): string | undefined {
  let best: { id: string; rank: number } | undefined;
  for (const id of candidates) {
    const g = guideStepFor(n, facts[id], mode);
    if (!g) continue;
    // A plan with nothing to fix is still in play, so it counts for more than one already finished.
    const rank = RANK[g.state] - (g.live ? 0.5 : 0);
    if (!best || rank < best.rank) best = { id, rank };
  }
  return best?.id ?? candidates[0];
}
