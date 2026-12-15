import { expect, test } from "@playwright/test";

import type { ChangeRequest, LeaveDetail, ReturnView } from "../src/lib/api/client";
import { guideStepFor, modeLine, pickLeaf, type AiMode, type TourFacts } from "../src/lib/tour-guide";

// The tour runs on shared synthetic leaves, so any visitor may meet any state. These tests give the
// guide a leave in every state it can be in and check the words, with no browser and no server.

const STEP = { interview: 1, cover: 2, approve: 3, ask: 4, change: 5, guard: 6, decide: 7 } as const;

type Over = Partial<{
  id: string;
  name: string;
  status: LeaveDetail["status"];
  ended: boolean;
  turns: number;
  duties: number;
  suggested: number;
  assignments: { status: "proposed" | "approved" }[];
  fails: { rule: string; message: string; refs: string[] }[];
  maker: string | null;
}>;

function leave(o: Over = {}): LeaveDetail {
  const fails = o.fails ?? [];
  const findings = [
    ...(o.suggested
      ? [{ rule: "R2", ok: false, message: "unconfirmed", refs: Array(o.suggested).fill("d") }]
      : [{ rule: "R2", ok: true, message: "", refs: [] }]),
    ...fails.map((f) => ({ ...f, ok: false })),
  ];
  return {
    id: o.id ?? "leave-nusrat",
    employee: { id: "nusrat", name: o.name ?? "Nusrat Jahan" },
    manager: { id: "rafiq", name: "Rafiq Ahmed" },
    status: o.status ?? "planning",
    ended: o.ended ?? false,
    turns: Array(o.turns ?? 0).fill({}),
    duties: Array(o.duties ?? 0).fill({}),
    assignments: (o.assignments ?? []).map((a, i) => ({ id: `a${i}`, ...a })),
    findings,
    plan_maker: o.maker === null ? null : { id: "rafiq", name: o.maker ?? "Rafiq Ahmed" },
  } as unknown as LeaveDetail;
}

const change = (
  status: "proposed" | "approved" | "rejected",
  text = "Arman can no longer settle advances.",
): ChangeRequest => ({ id: `c-${status}`, raw_text: text, status }) as unknown as ChangeRequest;

const item = (title: string, outcome: string, agreed: boolean | null) =>
  ({ duty_title: title, outcome, employee_agreed: agreed, phase_until: null }) as never;

const facts = (l: LeaveDetail, changes?: ChangeRequest[], items?: unknown[]): TourFacts => ({
  leave: l,
  changes,
  ret: items ? ({ items } as unknown as ReturnView) : undefined,
});

const g = (n: number, f: TourFacts | undefined, mode: AiMode = "prepared") => guideStepFor(n, f, mode);

const KARIM = {
  rule: "R4",
  message:
    "Karim Hossain: up to 12 h a week needed (9 h here, 3 h already covering other leave), 6 h available, weeks 1 to 26.",
  refs: ["karim"],
};
const STALE = {
  rule: "R7",
  message: "Karim Hossain: the availability answer is 90 days old.",
  refs: ["karim"],
};

test.describe("interview", () => {
  test("fresh data: start the interview and type the sentence", () => {
    const r = g(STEP.interview, facts(leave()))!;
    expect(r.state).toBe("todo");
    expect(r.text).toContain("Press Start the interview");
    expect(r.type).toContain("Donor A");
  });

  test("another visitor already started it: confirm the waiting duties, no sentence offered", () => {
    const r = g(STEP.interview, facts(leave({ turns: 3, duties: 6, suggested: 2 })))!;
    expect(r.state).toBe("todo");
    expect(r.text).toContain("already been started by another visitor");
    expect(r.text).toContain("2 duties wait");
    expect(r.type).toBeUndefined();
  });

  test("the duties are confirmed, or the leave moved on: it says an earlier visitor finished", () => {
    for (const l of [
      leave({ turns: 3, duties: 6 }),
      leave({ status: "active", turns: 3, duties: 6 }),
      leave({ status: "closed", turns: 3, duties: 6 }),
    ]) {
      const r = g(STEP.interview, facts(l))!;
      expect(r.state).toBe("done");
      expect(r.text).toContain("An earlier visitor already finished");
      expect(r.type).toBeUndefined();
    }
  });
});

test.describe("cover plan", () => {
  test("no Role Map yet: it waits for the interview", () => {
    expect(g(STEP.cover, facts(leave()))!.state).toBe("waiting");
    expect(g(STEP.cover, facts(leave({ turns: 2, duties: 4, suggested: 1 })))!.state).toBe("waiting");
  });

  test("ready to propose", () => {
    const r = g(STEP.cover, facts(leave({ turns: 3, duties: 6 })))!;
    expect(r.state).toBe("todo");
    expect(r.text).toContain("Press Propose cover");
  });

  test("the recorded capacity failure names Karim and Tanvir only in prepared mode", () => {
    const l = leave({ turns: 3, duties: 6, assignments: [{ status: "proposed" }], fails: [KARIM, STALE] });
    const prepared = g(STEP.cover, facts(l), "prepared")!;
    expect(prepared.text).toContain("set Karim Hossain's hours to 8");
    expect(prepared.text).toContain("move the monthly donor reconciliation to Tanvir");
    // After the hours are fixed only the capacity failure is left, so only the move is said.
    const later = g(
      STEP.cover,
      facts(leave({ turns: 3, duties: 6, assignments: [{ status: "proposed" }], fails: [KARIM] })),
      "prepared",
    )!;
    expect(later.text).not.toContain("set Karim");
    expect(later.text).toContain("move the monthly donor reconciliation to Tanvir");
    const live = g(STEP.cover, facts(l), "live")!;
    expect(live.text).toContain(KARIM.message);
    expect(live.text).not.toContain("Tanvir");
  });

  test("a proposal that is not the recorded one is described from its own findings", () => {
    const other = {
      rule: "R4",
      message: "Tanvir Ahmed: up to 9 h a week needed, 6 h available, weeks 2 to 20.",
      refs: ["tanvir"],
    };
    const noOne = { rule: "R3", message: "Bank relationship contact has no cover person.", refs: ["duty-9"] };
    for (const mode of ["prepared", "live"] as const) {
      const r = g(
        STEP.cover,
        facts(leave({ turns: 3, duties: 6, assignments: [{ status: "proposed" }], fails: [other, noOne] })),
        mode,
      )!;
      expect(r.state).toBe("todo");
      expect(r.text).toContain("Tanvir Ahmed: up to 9 h a week needed");
      expect(r.text).toContain("Bank relationship contact has no cover person");
      expect(r.text).not.toContain("Karim");
      expect(r.text).not.toContain("monthly donor reconciliation to Tanvir");
    }
  });

  test("a proposal that already passes has nothing to fix", () => {
    const r = g(STEP.cover, facts(leave({ turns: 3, duties: 6, assignments: [{ status: "proposed" }] })))!;
    expect(r.state).toBe("done");
    expect(r.text).toContain("nothing to fix");
  });

  test("already approved by an earlier visitor", () => {
    const r = g(
      STEP.cover,
      facts(leave({ status: "active", turns: 3, duties: 6, assignments: [{ status: "approved" }] })),
    )!;
    expect(r.state).toBe("done");
    expect(r.text).toContain("already approved by an earlier visitor");
  });
});

test.describe("approval", () => {
  const proposed = { turns: 3, duties: 6, assignments: [{ status: "proposed" as const }] };

  test("no plan, a failing plan, a passing plan, an approved plan", () => {
    expect(g(STEP.approve, facts(leave({ turns: 3, duties: 6 })))!.state).toBe("waiting");
    expect(g(STEP.approve, facts(leave({ ...proposed, fails: [KARIM] })))!.state).toBe("waiting");
    const ok = g(STEP.approve, facts(leave({ ...proposed, maker: "Rafiq Ahmed" })))!;
    expect(ok.state).toBe("todo");
    expect(ok.text).toContain("Rafiq Ahmed prepared this plan");
    expect(ok.text).toContain("R12");
    expect(
      g(STEP.approve, facts(leave({ status: "active", ...proposed, assignments: [{ status: "approved" }] })))!
        .state,
    ).toBe("done");
  });

  test("when the plan is without a recorded maker the words still make sense", () => {
    const r = g(STEP.approve, facts(leave({ ...proposed, maker: null })))!;
    expect(r.text).toContain("The person who prepared the plan");
  });
});

test.describe("handover and change reports", () => {
  const running = {
    id: "leave-farhana",
    name: "Farhana Islam",
    status: "active" as const,
    turns: 3,
    duties: 4,
  };

  test("a running leave: ask the question, in the right words for each AI", () => {
    const prepared = g(STEP.ask, facts(leave(running)), "prepared")!;
    expect(prepared.state).toBe("todo");
    expect(prepared.type).toBe("When is the monthly payroll run?");
    expect(prepared.text).toContain("recorded for exactly this question");
    const live = g(STEP.ask, facts(leave(running)), "live")!;
    expect(live.text).toContain("A live model answers only from the handover");
    expect(live.text).not.toContain("recorded for exactly");
  });

  test("an ended leave can no longer be asked: it points at the record", () => {
    for (const l of [
      leave({ ...running, status: "closed" }),
      leave({ ...running, status: "returning", ended: true }),
    ]) {
      const r = g(STEP.ask, facts(l))!;
      expect(r.state).toBe("gone");
      expect(r.text).toContain("While Farhana was away");
      expect(r.type).toBeUndefined();
    }
  });

  test("a change another visitor left waiting is shown, not asked for again", () => {
    const r = g(STEP.change, facts(leave(running), [change("proposed", "Payroll moved to Tuesday.")]))!;
    expect(r.state).toBe("todo");
    expect(r.text).toContain('already waiting from another visitor: "Payroll moved to Tuesday."');
    expect(r.type).toBeUndefined();
  });

  test("changes decided earlier do not stop a new report", () => {
    const r = g(STEP.change, facts(leave(running), [change("approved"), change("rejected")]))!;
    expect(r.state).toBe("todo");
    expect(r.type).toContain("new bank portal");
  });

  test("after the leave: the decided changes are counted and read from the record", () => {
    const r = g(
      STEP.change,
      facts(leave({ ...running, status: "closed" }), [change("approved"), change("rejected")]),
    )!;
    expect(r.state).toBe("gone");
    expect(r.text).toContain("2 reported changes were decided");
  });
});

test.describe("Return Guard", () => {
  const active = {
    status: "active" as const,
    turns: 3,
    duties: 6,
    assignments: [{ status: "approved" as const }],
  };

  test("before the plan is approved it waits; running, it says to press the jump", () => {
    expect(g(STEP.guard, facts(leave()))!.state).toBe("waiting");
    const r = g(STEP.guard, facts(leave(active), []))!;
    expect(r.state).toBe("todo");
    expect(r.text).toContain("scripted by code, not by AI");
  });

  test("a waiting change blocks the jump and the tour says so", () => {
    const r = g(STEP.guard, facts(leave(active), [change("proposed")]))!;
    expect(r.state).toBe("waiting");
    expect(r.text).toContain("refuses while one does");
  });

  test("returning with duties waiting: names them", () => {
    const l = leave({ ...active, status: "returning" });
    const r = g(
      STEP.guard,
      facts(
        l,
        [],
        [item("Staff advance settlements", "stays_with_cover", null), item("Payroll", "returns", true)],
      ),
    )!;
    expect(r.state).toBe("todo");
    expect(r.text).toContain("1 duty waiting");
    expect(r.text).toContain("Staff advance settlements");
  });

  test("a Return Guard that was already resolved, and a closed leave", () => {
    const resolved = g(
      STEP.guard,
      facts(
        leave({ ...active, status: "returning" }),
        [],
        [item("Staff advance settlements", "stays_with_cover", true)],
      ),
    )!;
    expect(resolved.state).toBe("done");
    expect(resolved.text).toContain("already clear");
    const closed = g(STEP.guard, facts(leave({ ...active, status: "closed" })))!;
    expect(closed.state).toBe("done");
    expect(closed.text).toContain("resolved by an earlier visitor");
  });

  test("the employee's decision: needed, already made, or the leave is closed", () => {
    const returning = leave({ ...active, status: "returning" });
    const needed = g(
      STEP.decide,
      facts(returning, [], [item("Staff advance settlements", "stays_with_cover", null)]),
    )!;
    expect(needed.state).toBe("todo");
    expect(needed.text).toContain("Return it to me");
    expect(
      g(STEP.decide, facts(returning, [], [item("Staff advance settlements", "stays_with_cover", false)]))!
        .state,
    ).toBe("todo");
    expect(
      g(STEP.decide, facts(returning, [], [item("Staff advance settlements", "stays_with_cover", true)]))!
        .state,
    ).toBe("done");
    expect(g(STEP.decide, facts(leave({ ...active, status: "closed" })))!.state).toBe("done");
    expect(g(STEP.decide, facts(leave(active)))!.state).toBe("waiting");
  });

  test("the explanation is described as recorded or live", () => {
    const l = leave({ ...active, status: "returning" });
    const items = [item("Staff advance settlements", "stays_with_cover", null)];
    expect(g(STEP.decide, facts(l, [], items), "prepared")!.text).toContain("the explanation is recorded");
    expect(g(STEP.decide, facts(l, [], items), "live")!.text).toContain("a live model describes");
  });
});

test.describe("choosing a leave", () => {
  const nusrat = (o: Over) => leave({ id: "leave-nusrat", ...o });
  const mahmud = (o: Over) => leave({ id: "leave-mahmud", name: "Mahmud Hasan", ...o });
  const proposedFail = {
    turns: 2,
    duties: 3,
    assignments: [{ status: "proposed" as const }],
    fails: [KARIM],
  };
  const approved = {
    status: "active" as const,
    turns: 2,
    duties: 3,
    assignments: [{ status: "approved" as const }],
  };
  const both = ["leave-nusrat", "leave-mahmud"];

  test("fresh data uses the first leave", () => {
    const f = {
      "leave-nusrat": facts(nusrat({ turns: 2, duties: 3 })),
      "leave-mahmud": facts(mahmud(proposedFail)),
    };
    expect(pickLeaf(STEP.cover, both, f, "prepared")).toBe("leave-nusrat");
  });

  test("when the first leave is already approved, the second is used", () => {
    const f = { "leave-nusrat": facts(nusrat(approved)), "leave-mahmud": facts(mahmud(proposedFail)) };
    expect(pickLeaf(STEP.cover, both, f, "prepared")).toBe("leave-mahmud");
    expect(
      pickLeaf(
        STEP.approve,
        both,
        { ...f, "leave-mahmud": facts(mahmud({ ...proposedFail, fails: [] })) },
        "prepared",
      ),
    ).toBe("leave-mahmud");
  });

  test("a second plan that passes is better than a first that is already approved", () => {
    const f = {
      "leave-nusrat": facts(nusrat(approved)),
      "leave-mahmud": facts(mahmud({ ...proposedFail, fails: [] })),
    };
    expect(pickLeaf(STEP.cover, both, f, "prepared")).toBe("leave-mahmud");
  });

  test("when every leave is already done the first is used and it says so", () => {
    const f = { "leave-nusrat": facts(nusrat(approved)), "leave-mahmud": facts(mahmud(approved)) };
    expect(pickLeaf(STEP.cover, both, f, "prepared")).toBe("leave-nusrat");
    expect(g(STEP.cover, f["leave-nusrat"])!.state).toBe("done");
  });

  test("a leave this account cannot read is ignored; with none readable the first is used", () => {
    expect(
      pickLeaf(
        STEP.cover,
        both,
        { "leave-nusrat": undefined, "leave-mahmud": facts(mahmud(proposedFail)) },
        "prepared",
      ),
    ).toBe("leave-mahmud");
    expect(pickLeaf(STEP.cover, both, {}, "prepared")).toBe("leave-nusrat");
  });

  test("the Return Guard prefers a running leave to a closed one", () => {
    const f = {
      "leave-nusrat": facts(nusrat({ ...approved, status: "closed" })),
      "leave-farhana": facts(leave({ id: "leave-farhana", name: "Farhana Islam", ...approved }), []),
    };
    expect(pickLeaf(STEP.guard, ["leave-nusrat", "leave-farhana"], f, "prepared")).toBe("leave-farhana");
  });

  test("nothing is chosen for a leave that has not loaded", () => {
    expect(g(STEP.cover, undefined)).toBeUndefined();
  });
});

test("every state tells the visitor which AI is running", () => {
  expect(modeLine("prepared")).toBe("Prepared replies: the AI answers are recorded, not live AI.");
  expect(modeLine("live")).toContain("Live AI");
  expect(modeLine("live")).toContain("can differ");
  expect(modeLine("unknown")).not.toBe(modeLine("live"));
  const l = leave();
  expect(g(STEP.interview, facts(l), "live")!.text).not.toBe(g(STEP.interview, facts(l), "prepared")!.text);
});
