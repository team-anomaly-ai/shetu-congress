import { expect, type APIRequestContext, type Page, request, test } from "@playwright/test";

// The shared practice tour runs on shared synthetic leaves, so a visitor may arrive after someone else
// has done part of it, or all of it. These tests put the real API in each of those states, then
// open the tour in a browser and read what it says. The offline demonstration (prepared replies)
// is what runs here; the live-AI wording is checked with a mocked health response.

const API = "http://localhost:8011";
const PASSWORD = "shetu-demo-2026";
const NUSRAT = "/api/v1/leaves/leave-nusrat";
const FARHANA = "/api/v1/leaves/leave-farhana";

test.beforeEach(async () => {
  const hr = await login("farzana");
  const reset = await hr.post("/api/v1/demo/reset");
  expect(reset.status()).toBe(204);
  await hr.dispose();
});

async function login(user: string): Promise<APIRequestContext> {
  const anon = await request.newContext({ baseURL: API });
  const session = await anon.post("/api/v1/session", { data: { username: user, password: PASSWORD } });
  const { token } = await session.json();
  await anon.dispose();
  return request.newContext({ baseURL: API, extraHTTPHeaders: { Authorization: `Bearer ${token}` } });
}

async function ok<T = Record<string, unknown>>(
  call: Promise<{ ok(): boolean; text(): Promise<string>; json(): Promise<unknown> }>,
): Promise<T> {
  const r = await call;
  expect(r.ok(), await r.text()).toBe(true);
  return (await r.json()) as T;
}

type Duty = { id: string; title: string; confirmed: boolean };
type Detail = { duties: Duty[]; assignments: { id: string; duty_id: string }[]; plan_version: string };
type Change = { id: string; status: string };
type ReturnItem = {
  id: string;
  outcome: string;
  phase_until: string | null;
  employee_agreed: boolean | null;
  revision: number;
};
type View = { items: ReturnItem[] };

/** Nusrat's interview: started, answered, and `confirm` of the suggested duties confirmed. */
async function interview(confirm: number | "all") {
  const me = await login("nusrat");
  await ok(me.post(`${NUSRAT}/interview/start`));
  const d = await ok<Detail>(
    me.post(`${NUSRAT}/interview/reply`, {
      data: { text: "protimash er 10 tarikh er age Donor A er expense reconcile kori" },
    }),
  );
  const todo = d.duties.filter((x) => !x.confirmed);
  for (const duty of confirm === "all" ? todo : todo.slice(0, confirm)) {
    await ok(me.patch(`/api/v1/duties/${duty.id}`, { data: { confirmed: true } }));
  }
  await me.dispose();
}

async function propose(): Promise<Detail> {
  const boss = await login("rafiq");
  const d = await ok<Detail>(boss.post(`${NUSRAT}/cover/propose`));
  await boss.dispose();
  return d;
}

/** The fix the offline demonstration expects: Karim's hours to 8, the reconciliation to Tanvir. */
async function fixPlan() {
  const boss = await login("rafiq");
  await ok(boss.put(`${NUSRAT}/availability/karim`, { data: { hours_per_week: 8 } }));
  const d = await ok<Detail>(boss.get(NUSRAT));
  const recon = d.duties.find((x) => x.title.startsWith("Monthly donor"))!;
  const a = d.assignments.find((x) => x.duty_id === recon.id)!;
  await ok(boss.patch(`/api/v1/assignments/${a.id}`, { data: { cover_person_id: "tanvir" } }));
  await boss.dispose();
}

async function approvePlan() {
  const hr = await login("farzana");
  const d = await ok<Detail>(hr.get(NUSRAT));
  await ok(hr.post(`${NUSRAT}/cover/approve`, { data: { plan_version: d.plan_version } }));
  await hr.dispose();
}

/** Open the return with the demo jump, then let the employee answer every duty waiting. */
async function jumpAndAnswer(leave: string, employee: string, answer: boolean) {
  const boss = await login("rafiq");
  const open = await ok<Change[]>(boss.get(`${leave}/changes`));
  for (const c of open.filter((x) => x.status === "proposed")) {
    await ok(boss.post(`/api/v1/changes/${c.id}/decision`, { data: { approve: false } }));
  }
  const view = await ok<View>(boss.post(`${leave}/demo/fast-forward`));
  await boss.dispose();
  if (!answer) return;
  const me = await login(employee);
  for (const i of view.items.filter(
    (x) => (x.outcome !== "returns" || x.phase_until) && x.employee_agreed !== true,
  )) {
    await ok(
      me.post(`/api/v1/return-items/${i.id}/decision`, {
        data: { decision: "return", revision: i.revision },
      }),
    );
  }
  await me.dispose();
}

async function closeLeave(leave: string) {
  const boss = await login("rafiq");
  await ok(boss.post(`${leave}/close`));
  await boss.dispose();
}

async function finishEverything() {
  await interview("all");
  await propose();
  await fixPlan();
  await approvePlan();
  await jumpAndAnswer(NUSRAT, "nusrat", true);
  await closeLeave(NUSRAT);
  await jumpAndAnswer(FARHANA, "farhana", true);
  await closeLeave(FARHANA);
}

const bar = (page: Page) => page.getByRole("region", { name: "Guided tour" });

async function startTour(page: Page) {
  await page.goto("/sign-in");
  await page.getByRole("button", { name: /Practice on shared data/ }).click();
  await expect(bar(page)).toContainText("step 1 of 8");
}

/** Moves forward to a step with Next step. Each step signs in as its own account before Next shows. */
async function toStep(page: Page, n: number) {
  const next = bar(page).getByRole("button", { name: "Next step" });
  for (;;) {
    const text = (await bar(page).textContent()) ?? "";
    const at = Number(/step (\d+) of 8/.exec(text)?.[1]);
    if (at >= n) break;
    await expect(next).toBeVisible({ timeout: 20_000 });
    await next.click();
    await expect(bar(page)).toContainText(`step ${at + 1} of 8`);
  }
  // The step's own account is signed in, so its leave is read as the person who acts.
  await expect(bar(page).getByRole("button", { name: /Continue as/ })).toHaveCount(0, { timeout: 20_000 });
}

test("fresh data: the tour starts at the interview and says which AI it is using", async ({ page }) => {
  test.setTimeout(90_000);
  await startTour(page);
  await expect(bar(page)).toContainText("Prepared replies, not live AI");
  await expect(bar(page)).toContainText("Prepared replies: the AI answers are recorded, not live AI.");
  await toStep(page, 2);
  await expect(page).toHaveURL(/leave-nusrat\?stage=map/);
  await expect(bar(page)).toContainText("Press Start the interview");
  const sample = bar(page).getByRole("button", { name: "Type it for me" });
  await expect(sample).toHaveCount(0);
  await page.getByRole("button", { name: "Start the interview" }).click();
  await sample.click();
  await expect(page.locator("#answer")).toHaveValue(/Donor A/);
  await bar(page).getByRole("button", { name: "Next step" }).click();
  await expect(bar(page)).toContainText("Finish the interview (step 2) first");
});

test("live AI: the tour says a model is answering and drops the recorded wording", async ({ page }) => {
  await page.route("**/healthz", async (route) => {
    const res = await route.fetch();
    const body = await res.json();
    await route.fulfill({ response: res, json: { ...body, ai_provider: "groq" } });
  });
  await startTour(page);
  await toStep(page, 2);
  await expect(bar(page)).toContainText("(Live AI)");
  await expect(bar(page)).toContainText("Live AI: a model answers now, so wording and proposals can differ");
  await expect(bar(page)).toContainText("A live model reads it, so the duties it finds can vary");
  await expect(bar(page)).not.toContainText("Prepared replies");
  await expect(bar(page)).not.toContainText("the replies are recorded");
});

test("an interview already started: the tour says so and offers no sentence", async ({ page }) => {
  test.setTimeout(90_000);
  await interview(1);
  await startTour(page);
  await toStep(page, 2);
  await expect(bar(page)).toContainText("is in progress");
  await expect(bar(page).getByRole("button", { name: "Type it for me" })).toHaveCount(0);
  // Another visitor finishes the confirmations while the tour is open: the words follow.
  const me = await login("nusrat");
  const d = await ok<Detail>(me.get(NUSRAT));
  for (const duty of d.duties.filter((x) => !x.confirmed)) {
    await ok(me.patch(`/api/v1/duties/${duty.id}`, { data: { confirmed: true } }));
  }
  await me.dispose();
  await expect(bar(page)).toContainText("This interview is complete", {
    timeout: 20_000,
  });
});

test("the plan is proposed or fixed by someone else: instructions follow the actual findings", async ({
  page,
}) => {
  test.setTimeout(120_000);
  await interview("all");
  await startTour(page);
  await toStep(page, 3);
  await expect(bar(page)).toContainText("Press Propose cover. The proposal is recorded");

  // Another visitor proposes while the tour is open.
  await propose();
  await expect(bar(page)).toContainText("Approval is locked", { timeout: 20_000 });
  await expect(bar(page)).toContainText("Karim Hossain");
  await expect(bar(page)).toContainText("set Karim Hossain's hours to 8");
  await expect(bar(page)).toContainText("move the monthly donor reconciliation to Tanvir");

  // Karim's hours are set: only the move is left to say.
  const boss = await login("rafiq");
  await ok(boss.put(`${NUSRAT}/availability/karim`, { data: { hours_per_week: 8 } }));
  await expect(bar(page)).not.toContainText("set Karim Hossain's hours to 8", { timeout: 20_000 });
  await expect(bar(page)).toContainText("move the monthly donor reconciliation to Tanvir");

  // A plan that fails differently (everything with Tanvir): the words come from the findings, not the script.
  const d = await ok<Detail>(boss.get(NUSRAT));
  for (const a of d.assignments) {
    await ok(boss.patch(`/api/v1/assignments/${a.id}`, { data: { cover_person_id: "tanvir" } }));
  }
  await expect(bar(page)).toContainText("Tanvir", { timeout: 20_000 });
  await expect(bar(page)).not.toContainText("move the monthly donor reconciliation to Tanvir", {
    timeout: 20_000,
  });
  await boss.dispose();

  // Proposed again and fixed as the demonstration expects: nothing left to fix.
  await propose();
  await fixPlan();
  await expect(bar(page)).toContainText("nothing to fix", { timeout: 20_000 });
});

test("the plan was already approved: the cover steps open Mahmud's leave instead", async ({ page }) => {
  test.setTimeout(120_000);
  await interview("all");
  await propose();
  await fixPlan();
  await approvePlan();
  await startTour(page);
  await toStep(page, 3);
  await expect(page).toHaveURL(/leave-mahmud\?stage=cover/);
  await expect(bar(page)).not.toContainText("already approved");
  await bar(page).getByRole("button", { name: "Next step" }).click();
  await expect(bar(page)).toContainText("step 4 of 8");
  await expect(page).toHaveURL(/leave-mahmud\?stage=cover/);
});

test("a Return Guard that is already resolved, and a leave that has closed, are said plainly", async ({
  page,
}) => {
  test.setTimeout(150_000);
  await finishEverything();
  await startTour(page);
  await toStep(page, 2);
  await expect(bar(page)).toContainText("This interview is complete");
  await toStep(page, 5);
  await expect(page).toHaveURL(/leave-farhana\?stage=during/);
  await expect(bar(page)).toContainText("Ask the handover is closed");
  await bar(page).getByRole("button", { name: "Next step" }).click();
  await expect(bar(page)).toContainText("While Farhana was away");
  await expect(bar(page)).toContainText("decided during it");
  await bar(page).getByRole("button", { name: "Next step" }).click();
  await expect(bar(page)).toContainText("is closed: its Return Guard was resolved");
  await expect(bar(page)).toContainText("HR can press Reset demo data");
  await expect(bar(page)).toContainText("The tour never resets anything");
  await bar(page).getByRole("button", { name: "Next step" }).click();
  await expect(bar(page)).toContainText("step 8 of 8");
  await expect(bar(page)).toContainText("the employee’s decision is recorded");
  // Starting again only moves the tour; the leaves stay closed.
  const again = bar(page).getByRole("button", { name: "Back to step 1" });
  await expect(again).toBeVisible();
  await expect(bar(page)).toContainText("does not reset the demo data");
  await again.click();
  await expect(bar(page)).toContainText("step 1 of 8");
  const hr = await login("rafiq");
  const nusrat = await ok<{ status: string }>(hr.get(NUSRAT));
  expect(nusrat.status).toBe("closed");
  await hr.dispose();
});

test("Return Guard resolved but the leave not yet closed: nothing is left for the employee", async ({
  page,
}) => {
  test.setTimeout(150_000);
  await interview("all");
  await propose();
  await fixPlan();
  await approvePlan();
  await jumpAndAnswer(NUSRAT, "nusrat", true);
  // Farhana's leave is finished as well, so Nusrat's is the one the tour reads.
  await jumpAndAnswer(FARHANA, "farhana", true);
  await closeLeave(FARHANA);
  await startTour(page);
  await toStep(page, 7);
  await expect(bar(page)).toContainText("The Return Guard for Nusrat is already clear");
  await bar(page).getByRole("button", { name: "Next step" }).click();
  await expect(bar(page)).toContainText("already clear, so there is nothing for the employee to decide");
});

test("partway through: the Return Guard is waiting, and the tour names the duty", async ({ page }) => {
  test.setTimeout(150_000);
  await interview("all");
  await propose();
  await fixPlan();
  await approvePlan();
  await jumpAndAnswer(NUSRAT, "nusrat", false);
  await startTour(page);
  await toStep(page, 7);
  await expect(bar(page)).toContainText("The Return Guard shows 1 duty waiting for Nusrat");
  await bar(page).getByRole("button", { name: "Next step" }).click();
  await expect(bar(page)).toContainText("You are Nusrat Jahan");
  await expect(bar(page)).toContainText("Press Explain");
});

test("the tour recovers from skipping the interview and locates the real action", async ({ page }) => {
  await startTour(page);
  await toStep(page, 3);
  const guide = bar(page);
  await guide.getByRole("button", { name: "Go to step 2" }).click();
  await expect(page).toHaveURL(/leave-nusrat\?stage=map/);
  await guide.getByRole("button", { name: "Show me where" }).click();
  await expect(page.getByRole("button", { name: "Start the interview" })).toBeFocused();
});

test("phone visitors can jump to Farhana, keep their draft and review the seeded change", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await startTour(page);
  const guide = bar(page);
  await guide.getByRole("combobox").selectOption("4");
  await expect(page).toHaveURL(/leave-farhana\?stage=during/);
  const question = page.getByRole("tabpanel").locator("#ask");
  await question.fill("Keep this draft");
  await guide.getByRole("button", { name: "Type it for me" }).click();
  await expect(guide).toContainText("Your draft was kept");
  await expect(question).toHaveValue("Keep this draft");
  await expect(question).toBeFocused();
  await guide.getByRole("button", { name: "Next step" }).click();
  await expect(guide).toContainText("waiting for review");
  await expect(guide).not.toContainText("from another visitor");
  await expect(guide).not.toContainText("overloads");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});

test("signing in as someone else mid-tour says how to carry on", async ({ page }) => {
  await startTour(page);
  await toStep(page, 2);
  await page.goto("/sign-in?user=farzana");
  await page.getByLabel("Password").fill("shetu-demo-2026");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(bar(page)).toContainText("Press Continue as Nusrat to carry on.");
  await expect(bar(page)).not.toContainText("Opening this step");
  await bar(page).getByRole("button", { name: "Continue as Nusrat" }).click();
  await expect(bar(page)).toContainText("You are Nusrat Jahan");
});
