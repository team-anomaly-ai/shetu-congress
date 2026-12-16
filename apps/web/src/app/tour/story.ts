import { QueryClient } from "@tanstack/react-query";
import type { ChangeRequest, LeaveDetail, Person, ReturnView, Schemas } from "@/lib/api/client";
import { needsAnswer } from "@/lib/return-guard";
import type { StageId } from "@/lib/stages";
import data from "./replay.json";

// Successive field changes captured from the seeded TestClient with replay enabled.
// Only the guided example adds the question and template change below.
const start = data.start as LeaveDetail;
const asking = { ...start, ...data.asking } as LeaveDetail;
const mapped = { ...asking, ...data.mapped } as LeaveDetail;
const confirmed = { ...mapped, ...data.confirmed } as LeaveDetail;
const risk = { ...confirmed, ...data.risk } as LeaveDetail;
const good = { ...risk, ...data.good } as LeaveDetail;
const active = { ...good, ...data.active } as LeaveDetail;
const returning = { ...active, ...data.returning } as LeaveDetail;
const guard = data.guard as ReturnView;
const clear = { ...guard, ...data.clear } as ReturnView;
const duty = mapped.duties.find((d) => d.title.startsWith("Monthly donor"))!;
const answer = duty.quote!;
const question = "When does Nusrat reconcile Donor A’s expenses?";
const report: ChangeRequest = {
  id: "tour-change",
  created_by_id: "tanvir",
  created_at: "2027-03-08T09:00:00Z",
  status: "proposed",
  raw_text: "We now use a new reporting template for the monthly donor reconciliation.",
  parsed: { kind: "duty_changed", duty_title: duty.title, duty_id: duty.id, match: "reporter" },
  effect: "return",
};
const citation: Schemas["HandoverReply"] = {
  answered: true,
  answer: "Before the 10th of each month.",
  sources: [{ kind: "interview", ref: "1", label: "Nusrat’s answer", text: answer }],
};
const { manager, employee } = start;
const hr = data.hr as Person;
const tanvir = active.team.find((p) => p.id === "tanvir")!;
export type Decision = "return" | "agree" | "dispute";
export const choices: Record<Decision, string> = {
  return: "Return it to me",
  agree: "I agree it stays",
  dispute: "Something is wrong",
};
const endings: Record<Decision, string> = {
  return: "Nusrat took the bank contact duty back. The Return Guard has cleared.",
  agree: "Nusrat agreed to leave the bank contact duty with Karim. The Return Guard has cleared.",
  dispute:
    "Nusrat challenged the transfer. The manager must resolve it with Nusrat before closing the leave.",
};
type Scene = {
  leave: LeaveDetail;
  person: Person;
  stage: StageId;
  target: string;
  title: string;
  hint: string;
  action: string;
  reply?: Schemas["HandoverReply"];
  draft?: string;
  change?: boolean;
  view?: ReturnView;
  decision?: boolean;
  end?: boolean;
};
export function story(decision: Decision | null): Scene[] {
  const result =
    decision === "return"
      ? clear
      : decision === null
        ? guard
        : {
            ...(decision === "agree" ? clear : guard),
            items: guard.items.map((item) =>
              needsAnswer(item)
                ? {
                    ...item,
                    employee_agreed: decision === "agree",
                    employee_note: decision === "dispute" ? "I want to discuss who handles bank calls." : "",
                    note: decision === "agree" ? "Nusrat agreed to the transfer." : item.note,
                  }
                : item,
            ),
          };
  return [
    {
      leave: start,
      person: employee,
      stage: "map",
      target: '[role="tablist"]',
      title: "Meet Nusrat",
      hint: "Nusrat is going on leave for six months. Follow the work across these four stages. Tap the highlight or use the guide. Nothing is saved.",
      action: "Find the interview",
    },
    {
      leave: start,
      person: employee,
      stage: "map",
      target: '[data-tour="interview"]',
      title: "Start with the employee",
      hint: "Nusrat knows which tasks are missing from the written job description. Start the interview to see a sample answer.",
      action: "Start the interview",
    },
    {
      leave: asking,
      person: employee,
      stage: "map",
      target: "form:has(#answer)",
      draft: answer,
      title: "A deadline in Banglish",
      hint: "In Banglish, Nusrat says Donor A’s expenses get checked before the 10th every month. Send this prepared answer to see what Shetu finds.",
      action: "Send sample answer",
    },
    {
      leave: mapped,
      person: employee,
      stage: "map",
      target: '[data-duty="' + duty.id + '"]',
      title: "Check the evidence",
      hint: "This task came from Nusrat’s own words. The quote stays with the duty. For this example, Nusrat confirms all six duties.",
      action: "Confirm and switch to Rafiq",
    },
    {
      leave: confirmed,
      person: manager,
      stage: "cover",
      target: '[data-tour="propose"]',
      title: "Plan temporary cover",
      hint: "Rafiq manages the team. Have Shetu suggest who could take each duty, then check whether the plan works.",
      action: "Propose cover",
    },
    {
      leave: risk,
      person: manager,
      stage: "cover",
      target: '[data-cover="karim"] > header',
      title: "Karim is 4 hours over",
      hint: "Karim has 8 hours free each week. This plan asks for 9, and 3 already go to covering Farhana. Approval is blocked.",
      action: "Find a task to move",
    },
    {
      leave: risk,
      person: manager,
      stage: "cover",
      target: '[data-assignment="' + duty.id + '"]',
      title: "Move the four-hour task",
      hint: "Tanvir has five hours left and can cover the donor reconciliation. Try moving this duty to Tanvir.",
      action: "Reassign to Tanvir",
    },
    {
      leave: good,
      person: manager,
      stage: "cover",
      target: '[data-cover="karim"] > header',
      title: "Karim now fits",
      hint: "5 hours here plus 3 hours for Farhana equals 8. Rafiq prepared the plan, so another person must approve it.",
      action: "Review as Farzana",
    },
    {
      leave: good,
      person: hr,
      stage: "cover",
      target: ".plan-approval",
      title: "An independent review",
      hint: "Farzana can approve this plan as HR. The checks pass and Farzana didn’t prepare it. This example won’t write to the audit log.",
      action: "Approve sample plan",
    },
    {
      leave: active,
      person: tanvir,
      stage: "during",
      target: "form:has(#ask)",
      draft: question,
      title: "Find the deadline",
      hint: "Nusrat is away. Tanvir can ask the handover instead of calling Nusrat.",
      action: "Ask the handover",
    },
    {
      leave: active,
      person: tanvir,
      stage: "during",
      target: '[data-tour="citation"]',
      reply: citation,
      title: "Trace the answer",
      hint: "The deadline comes from the interview you saw earlier. Without evidence, Shetu should say it doesn’t know.",
      action: "See what changed",
    },
    {
      leave: active,
      person: manager,
      stage: "during",
      target: ".decision-panel li",
      change: true,
      title: "Review Tanvir’s report",
      hint: "A new template affects donor reporting. Rafiq checks the linked duty before adding the change to Nusrat’s return review.",
      action: "Approve the update",
    },
    {
      leave: returning,
      person: manager,
      stage: "return",
      target: ".tour-guard header",
      view: guard,
      title: "Why can’t Rafiq close the leave?",
      hint: "Nusrat has agreed to the new template. A different duty, bank calls, stayed with Karim, and nobody asked Nusrat. Return Guard blocks closure.",
      action: "Switch to Nusrat",
    },
    {
      leave: returning,
      person: employee,
      stage: "return",
      target: ".tour-guard li",
      view: guard,
      decision: true,
      title: "Nusrat gets to decide",
      hint: "Karim covered bank calls temporarily. Take the duty back, agree to the transfer, or raise a dispute.",
      action: "",
    },
    {
      leave: returning,
      person: employee,
      stage: "return",
      target: ".tour-guard",
      view: result,
      end: true,
      title:
        decision === "dispute"
          ? "The leave stays open"
          : decision
            ? "The return check is clear"
            : "Nusrat’s decision is pending",
      hint: decision
        ? endings[decision]
        : "Skipping ahead never gives consent. Go back to choose what happens to the bank calls.",
      action: "Restart tour",
    },
  ];
}
export function snapshot(scene: Scene) {
  const cache = new QueryClient({
    defaultOptions: {
      queries: { staleTime: Infinity, retry: false, refetchOnWindowFocus: false, refetchOnReconnect: false },
    },
  });
  const { leave, person, view } = scene;
  const put = (key: string, value: unknown) => cache.setQueryData([key, leave.id, person.id], value);
  cache.setQueryData(["health"], { ai_provider: "replay" });
  put("leave", leave);
  put("return", view ?? null);
  put("changes", scene.change ? [report] : view ? [{ ...report, status: "approved" }] : []);
  put("away", [
    { kind: "change", at: report.created_at, by: "Tanvir Rahman", status: "approved", text: report.raw_text },
  ]);
  return cache;
}
