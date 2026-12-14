import { expect, type Page, request, test } from "@playwright/test";

const API = "http://localhost:8011";
const PASSWORD = "shetu-demo-2026";

// Every test starts from the same synthetic data: HR resets the demo through the API.
test.beforeEach(async () => {
  const api = await request.newContext({ baseURL: API });
  const session = await api.post("/api/v1/session", { data: { username: "farzana", password: PASSWORD } });
  const { token } = await session.json();
  const reset = await api.post("/api/v1/demo/reset", { headers: { Authorization: `Bearer ${token}` } });
  expect(reset.status()).toBe(204);
  await api.dispose();
});

async function signIn(page: Page, username: string) {
  await page.goto(`/sign-in?user=${username}`);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: /sign in/i }).click();
  await page.waitForURL((u) => !u.pathname.startsWith("/sign-in"));
}

test("sign-in rejects a wrong password and accepts the demo password", async ({ page }) => {
  await page.goto("/sign-in?user=rafiq");
  await page.getByLabel("Password").fill("not-the-password");
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(page.getByText("Wrong username or password.")).toBeVisible();

  await signIn(page, "rafiq");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Rafiq");
  const sidebar = page.getByRole("complementary", { name: "Shetu sidebar" });
  await expect(sidebar.getByRole("navigation", { name: "Workspace" })).toBeVisible();
});

test("signed-out visitors are sent to sign-in", async ({ page }) => {
  await page.goto("/leaves");
  await expect(page).toHaveURL(/\/sign-in/);
});

// These two move between accounts inside one page, without the reload that signIn() does.
test("signing out and in as someone else works without a reload", async ({ page }) => {
  await signIn(page, "rafiq");
  await page.getByRole("button", { name: /Rafiq Ahmed/ }).click();
  await page.getByRole("option", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/sign-in/);
  await page.getByRole("option", { name: /Nusrat Jahan/ }).click();
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(page.getByRole("button", { name: /Nusrat Jahan.*Employee/ })).toBeVisible();

  // And a second time, when the sign-in page has been left and come back to.
  await page.getByRole("button", { name: /Nusrat Jahan.*Employee/ }).click();
  await page.getByRole("option", { name: "Sign out" }).click();
  await expect(page.getByLabel("Password")).toHaveValue("");
  await page.getByRole("option", { name: /Farzana Haque/ }).click();
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(page.getByRole("button", { name: /Farzana Haque/ })).toBeVisible();
});

test("the account menu switches demo account in one step", async ({ page }) => {
  await signIn(page, "rafiq");
  await page.getByRole("button", { name: /Rafiq Ahmed/ }).click();
  await page.getByRole("option", { name: /Nusrat Jahan/ }).click();
  await expect(page.getByRole("button", { name: /Nusrat Jahan.*Employee/ })).toBeVisible();
  await expect(page).not.toHaveURL(/\/sign-in/);
});

test("the employee starts the interview and Shetu asks the first question", async ({ page }) => {
  await signIn(page, "nusrat");
  await page.goto("/leaves/leave-nusrat");
  await page.getByRole("button", { name: "Start the interview" }).click();
  const answer = page.getByLabel(/your answer/i);
  await expect(answer).toBeVisible();
  const match = page.getByRole("radio", { name: "Match me" });
  const english = page.getByRole("radio", { name: "English" });
  await match.press("ArrowRight");
  await expect(english).toBeChecked();
  await expect(english).toBeFocused();
  await page.keyboard.press("ArrowLeft");
  await expect(match).toBeChecked();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("region", { name: "Interview transcript" })).toBeFocused();

  await answer.fill("আমি কাজ করি");
  for (const composition of [{ isComposing: true }, { keyCode: 229 }]) {
    const uncancelled = await answer.evaluate(
      (el, init) =>
        el.dispatchEvent(
          new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true, ...init }),
        ),
      composition,
    );
    expect(uncancelled).toBe(true);
  }
  await expect(answer).toHaveValue("আমি কাজ করি");
  await answer.press("Shift+Enter");
  await expect(answer).toHaveValue("আমি কাজ করি\n");
  await answer.press("Enter");
  await expect(answer).toHaveValue("");
});

test("the interview stays open when the Role Map is complete after an answer", async ({ page }) => {
  await signIn(page, "nusrat");
  await page.goto("/leaves/leave-nusrat");
  await page.getByRole("button", { name: "Start the interview" }).click();
  const answer = page.getByLabel("Your answer");
  await answer.fill("I reconcile Donor A's expenses every month.");
  // No suggested duty left to confirm, which is when the Role Map counts as finished.
  await page.route(/\/leaves\/leave-nusrat(\/interview\/reply)?$/, async (route) => {
    const response = await route.fetch();
    const leave = await response.json();
    for (const f of leave.findings) if (f.rule === "R2") Object.assign(f, { ok: true, refs: [] });
    await route.fulfill({ response, json: leave });
  });
  await answer.press("Enter");
  const mapTab = page.getByRole("tab", { name: /Before leave/ });
  await expect(mapTab).toContainText("duties mapped");
  await expect(mapTab).toHaveAttribute("aria-selected", "true");
});

test("full-screen interview traps focus and restores the draft and trigger", async ({ page }) => {
  await signIn(page, "nusrat");
  await page.goto("/leaves/leave-nusrat");
  await page.getByRole("button", { name: "Start the interview" }).click();
  const answer = page.getByLabel("Your answer");
  await answer.fill("Monthly reconciliation");
  const open = page.getByRole("button", { name: "Open the chat full screen" });
  const dialog = page.getByRole("dialog", { name: "Interview" });
  await open.click();
  await expect(dialog.getByLabel("Your answer")).toBeFocused();
  const close = dialog.getByRole("button", { name: "Close the full-screen chat" });
  await close.press("Shift+Tab");
  await expect(dialog.getByRole("button", { name: "Send answer" })).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(close).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(open).toBeFocused();
  await expect(answer).toHaveValue("Monthly reconciliation");
  await open.click();
  await close.click();
  await expect(open).toBeFocused();
});

for (const username of ["rafiq", "nusrat", "farzana"]) {
  test(`overview and leaves fit narrow screens for ${username}`, async ({ page }) => {
    await signIn(page, username);
    for (const path of ["/", "/leaves"]) {
      if (path !== "/") await page.goto(path);
      await expect(page.getByRole("main")).toHaveCount(1);
      const employee = page.getByRole("cell", { name: /Nusrat Jahan/ }).first();
      await expect(employee).toBeVisible();
      for (const width of [768, 390, 360, 320]) {
        await page.setViewportSize({ width, height: 844 });
        await expect(employee).toBeVisible();
        await expect
          .poll(() => page.evaluate(() => document.documentElement.scrollWidth), {
            message: `${path} at ${width}px`,
          })
          .toBeLessThanOrEqual(width);
      }
    }
  });
}

test("a manager starts a new leave without giving a reason", async ({ page }) => {
  await signIn(page, "rafiq");
  await page.getByRole("link", { name: "Start a new leave" }).first().click();
  await expect(page.getByText("Shetu never asks why someone is away.")).toBeVisible();
  await page.getByRole("combobox", { name: "Who is going on leave" }).click();
  await page.getByRole("option", { name: /Karim Hossain/ }).click();
  await page.getByRole("button", { name: "Start the leave" }).click();
  await expect(page).toHaveURL(/\/leaves\/(?!new)/);
  await expect(page.getByRole("heading", { name: "Karim Hossain" })).toBeVisible();

  // A second open leave for the same person is refused.
  await page.goto("/leaves/new");
  await page.getByRole("combobox", { name: "Who is going on leave" }).click();
  await page.getByRole("option", { name: /Karim Hossain/ }).click();
  await page.getByRole("button", { name: "Start the leave" }).click();
  await expect(page.getByText(/already has a leave/)).toBeVisible();
});

test("maker-checker (R12): the person who prepared a plan cannot approve it, HR can", async ({
  page,
  browser,
}) => {
  await signIn(page, "rafiq");
  const approval = /Approve Mahmud's cover plan/;
  await expect(page.getByRole("cell", { name: /Mahmud/ }).first()).toBeVisible();
  await expect(
    page.getByRole("row", { name: /Mahmud/ }).getByRole("img", {
      name: /Before leave: .+, Cover plan: .+, During leave: .+, At return: /,
    }),
  ).toBeVisible();
  await expect(page.getByRole("link", { name: approval })).toHaveCount(0);
  await page.goto("/leaves/leave-mahmud");
  await page.getByText("Cover plan", { exact: true }).first().click();
  await expect(page.getByText(/You prepared this plan, so someone else approves it/)).toBeVisible();
  await expect(page.getByRole("button", { name: /Approve plan/ })).toBeDisabled();

  const hr = await browser.newContext();
  const hrPage = await hr.newPage();
  await signIn(hrPage, "farzana");
  await hrPage.getByRole("link", { name: approval }).click();
  await expect(hrPage).toHaveURL(/\/leaves\/leave-mahmud$/);
  await hrPage.getByRole("tab", { name: /Cover plan/ }).click();
  await expect(hrPage.getByText(/Prepared by Rafiq Ahmed/)).toBeVisible();
  await expect(hrPage.getByRole("button", { name: /Approve plan as Farzana/ })).toBeEnabled();
  await hrPage.getByRole("button", { name: /Approve plan as Farzana/ }).click();
  await expect(hrPage.getByRole("button", { name: "Plan approved" })).toBeVisible();
  await hrPage.goto("/");
  await expect(hrPage.getByRole("cell", { name: /Mahmud/ }).first()).toBeVisible();
  await expect(hrPage.getByRole("link", { name: approval })).toHaveCount(0);
  await hr.close();
});

test("signing authority (R10) blocks approval and 'Why?' shows the evidence", async ({ page }) => {
  await signIn(page, "rafiq");
  await page.goto("/leaves/leave-mahmud");
  await page.getByText("Cover plan", { exact: true }).first().click();
  await expect(
    page.getByText("Everyone holding a signing duty is allowed to sign that amount."),
  ).toBeVisible();

  await page.getByRole("button", { name: "Why?" }).nth(1).click();
  await expect(page.getByText("2 of 4 spare h/wk")).toBeVisible();

  await page.getByRole("button", { name: "Change" }).first().click();
  await page.getByLabel("Signing amount in taka").fill("80000");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText(/Sumaiya Akter can sign up to Tk 50,000/).first()).toBeVisible();
  await expect(page.getByRole("button", { name: /Approve plan/ })).toBeDisabled();
});

test("a cover colleague opens their signed link with no account and asks the handover", async ({
  page,
  browser,
}) => {
  await signIn(page, "rafiq");
  await page.goto("/leaves/leave-farhana");
  await page.getByText("Cover plan", { exact: true }).first().click();
  await page.getByRole("button", { name: /Karim Hossain/ }).click();
  await expect(page.getByText(/Dear Karim/)).toBeVisible();
  const href = await page.getByRole("link", { name: /Open Karim/ }).getAttribute("href");
  expect(href).toMatch(/^\/cover\//);

  const fresh = await browser.newContext({ viewport: { width: 390, height: 844 } });
  const phone = await fresh.newPage();
  await phone.goto(href!);
  await expect(phone.getByRole("heading", { name: /covering for Farhana/ })).toBeVisible();
  await expect(phone.getByText("Bank reconciliation, operating account")).toBeVisible();
  await expect(phone.getByText("Monthly payroll run")).toHaveCount(0); // Nabila's duty, not Karim's
  await phone.getByLabel("Your question").fill("Reconciliation kobe korte hoy?");
  await phone.getByRole("button", { name: "Ask" }).click();
  await expect(phone.getByText(/Role Map · Bank reconciliation/)).toBeVisible();
  await phone.getByLabel("What changed?").fill("Ami next week theke reconciliation korte parbo na");
  await phone.getByRole("button", { name: "Report change" }).click();
  await expect(phone.getByText(/Recorded for Rafiq Ahmed to decide/)).toBeVisible();

  const coverApi = "**/api/v1/cover/*";
  await phone.route(coverApi, (route) => route.abort("failed"), { times: 1 });
  await phone.reload();
  const unavailable = phone.getByRole("heading", { name: "Could not load the cover plan" });
  await expect(unavailable).toBeVisible();
  await expect(phone.getByText("Synthetic demo data", { exact: true })).toBeVisible();
  await expect(phone.getByText("This link is no longer active")).toHaveCount(0);
  await phone.route(coverApi, (route) => route.fulfill({ status: 503, json: {} }), { times: 1 });
  const retry = phone.getByRole("button", { name: "Try again" });
  await Promise.all([phone.waitForResponse((response) => response.status() === 503), retry.click()]);
  await expect(unavailable).toBeVisible();
  await retry.click();
  await expect(phone.getByRole("heading", { name: /covering for Farhana/ })).toBeVisible();

  await phone.goto("/cover/forged.link.1.x");
  await expect(phone.getByRole("heading", { level: 1, name: "This link is no longer active" })).toBeVisible();
  await expect(phone.getByText("Synthetic demo data", { exact: true })).toBeVisible();
  await expect(retry).toHaveCount(0);
  await fresh.close();
});

test("HR sees every leave and can reset the demo", async ({ page }) => {
  await signIn(page, "farzana");
  await page.goto("/leaves");
  await expect(page.getByRole("cell", { name: /Nusrat Jahan/ }).first()).toBeVisible();
  await page.getByRole("button", { name: "Reset demo data" }).click();
  await page.getByRole("button", { name: "Reset", exact: true }).click();
  await expect(page.getByRole("button", { name: "Reset demo data" })).toBeVisible();
});

test("a lighter start: the employee sets return needs, accepts phasing, the manager approves", async ({
  page,
}) => {
  await signIn(page, "imran");
  await page.goto("/leaves/leave-imran");
  await page.getByRole("tab", { name: /At return/ }).click();
  await page.getByRole("button", { name: "Set my return needs" }).click();
  await page.getByRole("button", { name: "4 weeks" }).click();
  await page.getByLabel("Hours a week I can take on from my duties").fill("3");
  await page.getByLabel("No travel or field visits in these weeks").check();
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText("Shetu suggests keeping these with cover a little longer")).toBeVisible();
  await page.getByRole("button", { name: "Use this plan" }).click();
  await expect(page.getByText("Waiting for Rafiq Ahmed to approve.")).toBeVisible();

  await page.evaluate(() => localStorage.clear()); // sign out
  await signIn(page, "rafiq");
  await page.goto("/leaves/leave-imran");
  await page.getByRole("tab", { name: /At return/ }).click();
  await page.getByRole("button", { name: "Approve the phased return" }).click();
  await expect(page.getByText("Phased return, approved by Rafiq Ahmed")).toBeVisible();
  await expect(page.getByRole("button", { name: "Close the leave" })).toBeEnabled();
});

test("the returning employee sees what happened while they were away", async ({ page }) => {
  await signIn(page, "imran");
  await page.goto("/leaves/leave-imran");
  await page.getByRole("tab", { name: /At return/ }).click();
  await expect(page.getByText("While you were away")).toBeVisible();
  await expect(page.getByText(/expense sheets on the 5th/)).toBeVisible();
  await expect(page.getByText(/asked, not answered/)).toBeVisible();
});

test("picking a suggested account opens the screen it describes", async ({ page }) => {
  await page.goto("/sign-in");
  await page.getByRole("option", { name: /check a cover plan against the rules/ }).click();
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(page).toHaveURL(/\/leaves\/leave-mahmud/);
});

test("the audit log reads as sentences", async ({ page }) => {
  await signIn(page, "rafiq");
  await page.goto("/audit");
  await expect(page.getByText(/Jannat Ferdous reported a change: Sub-grantee offices/)).toBeVisible();
});

test("mandatory leave: HR sees who has scheduled it, a manager can start a leave from a row", async ({
  page,
  browser,
}) => {
  await signIn(page, "farzana");
  await page.goto("/compliance");
  await expect(page.getByRole("heading", { name: "Mandatory leave" })).toBeVisible();
  await expect(page.getByText(/one unbroken block of 10 days/)).toBeVisible();
  await expect(page.getByText("Nusrat Jahan")).toBeVisible();
  await expect(page.getByRole("link", { name: "Start leave" })).toHaveCount(0); // HR cannot start leaves
  await expect(page.getByRole("columnheader")).toHaveCount(4);

  const mgr = await browser.newContext();
  const mgrPage = await mgr.newPage();
  await signIn(mgrPage, "rafiq");
  await mgrPage.goto("/compliance");
  await expect(mgrPage.getByRole("columnheader", { name: "Action" })).toBeAttached();
  await mgrPage.getByRole("link", { name: "Start leave" }).first().click();
  await expect(mgrPage).toHaveURL(/\/leaves\/new\?employee=.+&days=10/);
  await mgr.close();
});

test("the docs page is public and lists every rule", async ({ page }) => {
  await page.goto("/docs"); // not signed in
  await expect(page.getByRole("heading", { level: 1 })).toContainText("keeps a job safe");
  for (const id of ["R1", "R9", "R10", "R12"]) {
    await expect(page.getByRole("cell", { name: id, exact: true })).toBeVisible();
  }
  await expect(page.getByText("The AI never approves anything")).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  const tables = page.getByRole("region").filter({ has: page.getByRole("table") });
  await expect(tables).toHaveCount(4);
  for (const region of await tables.all()) {
    await region.focus();
    await expect(region).toBeFocused();
    await page.keyboard.press("ArrowRight");
    await expect.poll(() => region.evaluate((el) => el.scrollLeft)).toBeGreaterThan(0);
  }
});
