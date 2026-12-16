"use client";

import { useQueries, useQuery } from "@tanstack/react-query";

import {
  api,
  type ChangeRequest,
  type LeaveDetail,
  type Person,
  type ReturnView,
  unwrap,
} from "@/lib/api/client";
import { formatDate } from "@/lib/format";
import { RULE_NAME } from "@/lib/labels";
import { type Stage, computeStages } from "@/lib/stages";

export type LeaveRow = {
  leave: LeaveDetail;
  stages: Stage[];
  changes: ChangeRequest[];
  ret?: ReturnView;
};

export type Task = {
  id: string;
  leaveId: string;
  stage: Stage["id"];
  title: string;
  detail: string;
  tone: "crimson" | "gold";
};

/** Every leave the persona can see, with its detail, open changes and return state. */
export function useWorkspace(me: Person | null) {
  const list = useQuery({
    queryKey: ["overview", "leaves", me?.id],
    queryFn: () => unwrap(api.GET("/api/v1/leaves")),
    enabled: Boolean(me),
  });
  const ids = list.data?.map((l) => l.id) ?? [];
  const results = useQueries({
    queries: ids.map((id) => ({
      queryKey: ["overview", "row", id, me?.id],
      queryFn: async (): Promise<LeaveRow> => {
        const p = { params: { path: { leave_id: id } } };
        const [leave, changes, ret] = await Promise.all([
          unwrap(api.GET("/api/v1/leaves/{leave_id}", p)),
          unwrap(api.GET("/api/v1/leaves/{leave_id}/changes", p)),
          unwrap(api.GET("/api/v1/leaves/{leave_id}/return", p)),
        ]);
        return { leave, changes, ret, stages: computeStages(leave, changes, ret) };
      },
    })),
  });
  const rows: LeaveRow[] = results.flatMap((r) => (r.data ? [r.data] : []));
  const loading = list.isLoading || results.some((r) => r.isLoading);
  return { rows, loading };
}

/** After the last day, cover that was never approved is history and nobody's task. */
export function hasPendingPlan(leave: LeaveDetail) {
  const over = leave.status === "closed" || (leave.status === "returning" && leave.ended);
  return !over && leave.assignments.some((a) => a.status === "proposed");
}

/** What this persona needs to do now, derived from the same rules the API enforces. */
export function tasksFor(me: Person, rows: LeaveRow[]): Task[] {
  const tasks: Task[] = [];
  for (const { leave: l, changes, ret } of rows) {
    const first = l.employee.name.split(" ")[0];
    const pending = hasPendingPlan(l);
    const manager = me.id === l.manager.id;
    const hr = me.role === "hr" && me.organization === l.employee.organization;
    // can_approve reports plan readiness. R12 also depends on who is viewing it.
    if ((manager || hr) && l.plan_maker?.id !== me.id && pending && l.can_approve)
      tasks.push({
        id: `${l.id}-approve`,
        leaveId: l.id,
        stage: "cover",
        tone: "gold",
        title: `Approve ${first}'s cover plan`,
        detail: "Every rule passes",
      });
    if (manager) {
      const ask = new Set(l.capacity.filter((c) => c.ask_again).map((c) => c.person_id));
      const unanswered = new Set(
        l.assignments
          .filter((a) => pending && a.status === "proposed")
          .map((a) => a.cover_person_id)
          .filter((p): p is string => Boolean(p) && ask.has(p!)),
      );
      const failing = l.findings.filter((f) => !f.ok && f.rule !== "R2");
      if (l.duties.length && !l.assignments.length)
        tasks.push({
          id: `${l.id}-propose`,
          leaveId: l.id,
          stage: "cover",
          tone: "gold",
          title: `Propose cover for ${first}`,
          detail: `${l.duties.length} duties mapped and ready to plan`,
        });
      if (unanswered.size)
        tasks.push({
          id: `${l.id}-avail`,
          leaveId: l.id,
          stage: "cover",
          tone: "gold",
          title: `Answer ${unanswered.size} availability ${unanswered.size === 1 ? "question" : "questions"}`,
          detail: `Needed before ${first}'s plan can be approved`,
        });
      else if (pending && failing.length)
        tasks.push({
          id: `${l.id}-fail`,
          leaveId: l.id,
          stage: "cover",
          tone: "crimson",
          title: `${first}'s cover plan is blocked`,
          detail: `${failing[0].rule} ${RULE_NAME[failing[0].rule]}: ${failing[0].message}`,
        });
      const open = changes.filter((c) => c.status === "proposed").length;
      if (open)
        tasks.push({
          id: `${l.id}-changes`,
          leaveId: l.id,
          stage: "during",
          tone: "gold",
          title: `Decide ${open} reported ${open === 1 ? "change" : "changes"}`,
          detail: `During ${first}'s leave`,
        });
      if (ret && l.status === "active" && !ret.open_problem)
        tasks.push({
          id: `${l.id}-open-return`,
          leaveId: l.id,
          stage: "return",
          tone: "gold",
          title: `Open ${first}'s return check`,
          detail: `${first} returns after ${formatDate(l.ends_on)}`,
        });
      if (ret && !ret.finding.ok)
        tasks.push({
          id: `${l.id}-r8`,
          leaveId: l.id,
          stage: "return",
          tone: "crimson",
          title: `${first}'s return is blocked`,
          detail: `R8: ${ret.finding.message}`,
        });
    }
    if (me.id === l.employee.id) {
      if (!l.turns.length)
        tasks.push({
          id: `${l.id}-interview`,
          leaveId: l.id,
          stage: "map",
          tone: "gold",
          title: "Start your interview",
          detail: "About 15 minutes, in Bangla, English or Banglish",
        });
      const r2 = l.findings.find((f) => f.rule === "R2" && !f.ok);
      if (r2)
        tasks.push({
          id: `${l.id}-confirm`,
          leaveId: l.id,
          stage: "map",
          tone: "gold",
          title: `Answer ${r2.refs.length} suggested ${r2.refs.length === 1 ? "duty" : "duties"}`,
          detail: "Shetu thinks you may do these; only you can confirm",
        });
      if (ret && !ret.finding.ok)
        tasks.push({
          id: `${l.id}-decide`,
          leaveId: l.id,
          stage: "return",
          tone: "crimson",
          title: "Decide what happens to your duties",
          detail: "Nothing that differs from your job is settled without your answer",
        });
    }
  }
  return tasks;
}
