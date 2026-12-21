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
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Overview");
  await expect(page.getByRole("button", { name: /Rafiq Ahmed.*Manager/ })).toBeVisible();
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
  // The choice shows at once; wait for it to be saved before changing it again.
  await expect(page.getByText(/Saving|Asking again/)).toBeHidden();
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
      const employee = page.getByRole("link", { name: /Open leave for Nusrat Jahan/ }).first();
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
  await page.getByRole("link", { name: "New leave" }).first().click();
  await expect(page.getByText("Shetu never asks why someone is away.")).toBeVisible();
  await page.getByRole("combobox", { name: "Who is going on leave" }).click();
  // The list is grouped by team and can be searched by name, job or team.
  await page.getByRole("combobox", { name: "Search people" }).fill("Accounts Officer");
  await expect(page.getByRole("option")).toHaveCount(1);
  await page.getByRole("option", { name: /Karim Hossain/ }).click();
  await page.getByRole("button", { name: "Create leave" }).click();
  await expect(page).toHaveURL(/\/leaves\/(?!new)/);
  await expect(page.getByRole("heading", { name: "Karim Hossain" })).toBeVisible();

  // A second open leave for the same person is refused.
  await page.goto("/leaves/new");
  await page.getByRole("combobox", { name: "Who is going on leave" }).click();
  await page.getByRole("option", { name: /Karim Hossain/ }).click();
  await page.getByRole("button", { name: "Create leave" }).click();
  await expect(page.getByText(/already has a leave/)).toBeVisible();
});

test("maker-checker (R12): the person who prepared a plan cannot approve it, HR can", async ({
  page,
  browser,
}) => {
  await signIn(page, "rafiq");
  const approval = /Approve Mahmud's cover plan/;
  await expect(page.getByRole("link", { name: /Open leave for Mahmud/ }).first()).toBeVisible();
  await expect(
    page
      .getByRole("listitem")
      .filter({ has: page.getByRole("link", { name: /Open leave for Mahmud/ }) })
      .getByRole("img", {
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
  await expect(hrPage).toHaveURL(/\/leaves\/leave-mahmud\?stage=cover$/);
  await expect(hrPage.getByRole("tab", { name: /Cover plan/ })).toHaveAttribute("aria-selected", "true");
  await expect(hrPage.getByText("Prepared by Rafiq Ahmed", { exact: true })).toBeVisible();
  await expect(
    hrPage.getByRole("list", { name: "Rules check" }).getByText(/Prepared by Rafiq Ahmed/),
  ).toBeVisible();
  await expect(hrPage.getByRole("button", { name: /Approve plan as Farzana/ })).toBeEnabled();
  await hrPage.getByRole("button", { name: /Approve plan as Farzana/ }).click();
  await expect(hrPage.getByRole("button", { name: "Plan approved" })).toBeVisible();
  await hrPage.goto("/");
  await expect(hrPage.getByRole("link", { name: /Open leave for Mahmud/ }).first()).toBeVisible();
  await expect(hrPage.getByRole("link", { name: approval })).toHaveCount(0);
  await hr.close();
});

test("signing authority (R10) blocks approval and 'Why this person' shows the evidence", async ({ page }) => {
  await signIn(page, "rafiq");
  await page.goto("/leaves/leave-mahmud");
  await page.getByText("Cover plan", { exact: true }).first().click();
  await expect(
    page.getByText("Everyone holding a signing duty is allowed to sign that amount."),
  ).toBeVisible();

  await page
    .getByRole("region", { name: "Sumaiya Akter" })
    .getByRole("button", { name: "Why this person" })
    .click();
  await expect(page.getByText("2 of 5 spare h/wk")).toBeVisible();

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

  // Shetu sends nothing: the manager copies the link or sends the message from their own mail app.
  const url = new URL(href!, page.url()).href;
  const mail = await page.getByRole("link", { name: "Open in email" }).getAttribute("href");
  expect(mail).toMatch(/^mailto:\?subject=You%20are%20covering%20for%20Farhana/);
  expect(decodeURIComponent(mail!)).toContain(`Your private link: ${url}`);
  await page.context().grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.getByRole("button", { name: "Copy link" }).click();
  await expect(page.getByText("Link copied.")).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(url);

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
  await expect(page.getByRole("link", { name: /Open leave for Nusrat Jahan/ }).first()).toBeVisible();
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
  await expect(page.getByText(/expense sheets on the 5th/).first()).toBeVisible();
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
  await page.getByRole("button", { name: /Change reported.*Imran Kabir/ }).click();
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
  await expect(page.getByRole("link", { name: "New leave" })).toHaveCount(0); // HR cannot start leaves
  await expect(page.getByRole("columnheader")).toHaveCount(4);

  const mgr = await browser.newContext();
  const mgrPage = await mgr.newPage();
  await signIn(mgrPage, "rafiq");
  await mgrPage.goto("/compliance");
  await expect(mgrPage.getByRole("columnheader", { name: "Action" })).toBeAttached();
  await mgrPage.getByRole("link", { name: "New leave" }).first().click();
  await expect(mgrPage).toHaveURL(/\/leaves\/new\?employee=.+&days=10/);
  await mgr.close();
});

test("leave cards open the right record and the cover alert leads to both editable forms", async ({
  page,
}) => {
  await signIn(page, "rafiq");
  await page.getByRole("link", { name: /Open leave for Farhana Islam/ }).click();
  await expect(page).toHaveURL(/leave-farhana$/);
  await page.getByRole("tab", { name: /Cover plan/ }).click();
  const colleague = page.getByRole("region", { name: "Nabila Rahman" });
  await expect(colleague.getByText("Monthly payroll run")).toBeVisible();
  await expect(colleague.getByText("Provident fund statement")).toBeVisible();
  await page.getByRole("button", { name: "Review change" }).click();
  await expect(page.getByRole("tab", { name: /During leave/ })).toHaveAttribute("aria-selected", "true");
  await page.getByLabel("What changed?").fill("The deadline moved to Friday.");
  await page.getByLabel("Your question").fill("When is payroll due?");
  await expect(page.getByRole("button", { name: "Report a change" })).toBeEnabled();
  await expect(page.getByRole("button", { name: "Ask", exact: true })).toBeEnabled();
});

test("an explicit stage link overrides the default until the viewer changes tabs", async ({ page }) => {
  await signIn(page, "rafiq");
  await page.goto("/leaves/leave-nusrat?stage=cover");
  await expect(page.getByRole("tab", { name: /Cover plan/ })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("button", { name: "Propose cover" })).toBeDisabled();
  await page.getByRole("tab", { name: /Before leave/ }).click();
  await expect(page.getByRole("tab", { name: /Before leave/ })).toHaveAttribute("aria-selected", "true");
});

test("hovering another sidebar link keeps only the current page highlighted", async ({ page }) => {
  await signIn(page, "rafiq");
  await page.goto("/audit");
  const nav = page.getByRole("navigation", { name: "Workspace" });
  const audit = nav.getByRole("link", { name: "Audit log" });
  const mandatory = nav.getByRole("link", { name: "Mandatory leave" });
  await expect(audit).toHaveAttribute("aria-current", "page");
  const selected = await audit.evaluate((link) => getComputedStyle(link).backgroundColor);
  await mandatory.hover();
  await expect(mandatory).not.toHaveCSS("background-color", selected);
  await expect(audit).toHaveCSS("background-color", selected);
  await mandatory.click();
  await expect(mandatory).toHaveAttribute("aria-current", "page");
  await expect(mandatory).toHaveCSS("background-color", selected);
  await expect(audit).not.toHaveCSS("background-color", selected);
});

test("phone navigation reveals the selected workspace page", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await signIn(page, "rafiq");
  await page.getByRole("button", { name: /Toggle Sidebar/i }).click();
  const drawer = page.getByRole("dialog");
  await drawer.getByRole("link", { name: "People", exact: true }).click();
  await expect(page).toHaveURL(/people$/);
  await expect(drawer).toBeHidden();
  await expect(page.getByRole("heading", { level: 1, name: "People" })).toBeVisible();
  await expect(page.getByRole("cell", { name: "Manager", exact: true }).first()).toBeVisible();
  for (const path of ["/people", "/compliance"]) {
    if (path === "/compliance") await page.goto(path);
    const table = page.getByRole("table");
    await expect(table).toBeVisible();
    const bounds = await table.boundingBox();
    expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(390);
  }
});

test("an uncovered duty remains visible and can be reassigned from its own card", async ({ page }) => {
  await signIn(page, "rafiq");
  await page.goto("/leaves/leave-mahmud");
  await page.getByRole("tab", { name: /Cover plan/ }).click();
  const assignment = page.getByRole("combobox", { name: /Vendor quotation comparisons/ });
  await assignment.click();
  await page.getByRole("option", { name: "No owner" }).click();
  const orphan = page.getByRole("region", { name: "No owner" });
  await expect(orphan.getByText("Vendor quotation comparisons")).toBeVisible();
  await orphan.getByRole("combobox").click();
  await page.getByRole("option", { name: /Arman Chowdhury/ }).click();
  await expect(
    page.getByRole("region", { name: "Arman Chowdhury" }).getByText("Vendor quotation comparisons"),
  ).toBeVisible();
  await expect(orphan).toHaveCount(0);
});

test("hours are one total: cover on another leave fills a colleague, moving a duty fixes it", async ({
  page,
}) => {
  const api = "http://localhost:8011/api/v1";
  const token = async (username: string) => {
    const r = await page.request.post(`${api}/session`, {
      data: { username, password: "shetu-demo-2026" },
    });
    return { Authorization: `Bearer ${(await r.json()).token}` };
  };
  const me = await token("nusrat");
  const nusrat = `${api}/leaves/leave-nusrat`;
  await page.request.post(`${nusrat}/interview/start`, { headers: me });
  const reply = await page.request.post(`${nusrat}/interview/reply`, {
    headers: me,
    data: { text: "protimash er 10 tarikh er age Donor A er expense reconcile kori" },
  });
  for (const d of (await reply.json()).duties)
    await page.request.patch(`${api}/duties/${d.id}`, { headers: me, data: { confirmed: true } });

  await signIn(page, "rafiq");
  await page.goto("/leaves/leave-nusrat?stage=cover");
  await page.getByRole("button", { name: "Propose cover" }).click();
  // Karim's last answer is old, so Shetu asks again and says what he already holds.
  const question = page.getByRole("group", { name: /Karim Hossain take on in total/ });
  await expect(question).toContainText("3 h already go to Farhana Islam's leave");
  await question.getByRole("button", { name: "8 h", exact: true }).click();
  const karim = page.getByRole("region", { name: "Karim Hossain" });
  await expect(karim).toContainText("4 h over");
  await expect(karim).toContainText("Already covering Farhana Islam");
  await expect(page.getByText(/12 h a week needed \(9 h here, 3 h already covering/).first()).toBeVisible();

  await karim.getByRole("combobox", { name: /Monthly donor reconciliation/ }).click();
  await page.getByRole("option", { name: /Tanvir Rahman/ }).click();
  await expect(karim).toContainText("Fully allocated");
  await expect(page.getByText("No one is asked for more hours than they can spare.")).toBeVisible();
});

test("the audit log scrolls across dates and down employees with both headers pinned", async ({ page }) => {
  await page.setViewportSize({ width: 1920, height: 720 });
  await signIn(page, "rafiq");
  await page.goto("/audit");
  const grid = page.getByRole("region", { name: "Audit activity by date" });
  const earlier = page.getByRole("button", { name: "Earlier" });
  const later = page.getByRole("button", { name: "Later" });
  await expect(earlier).toBeEnabled();
  const employee = grid.getByRole("rowheader").first();
  const date = grid.getByRole("columnheader").last();
  const left = (await employee.boundingBox())!.x;
  const top = (await date.boundingBox())!.y;
  const latest = await grid.evaluate((el) => el.scrollLeft);
  await earlier.click();
  await expect.poll(() => grid.evaluate((el) => el.scrollLeft)).toBeLessThan(latest);
  expect((await employee.boundingBox())!.x).toBeCloseTo(left);
  await grid.evaluate((el) => (el.scrollTop = el.scrollHeight));
  expect(await grid.evaluate((el) => el.scrollTop)).toBeGreaterThan(0);
  expect((await date.boundingBox())!.y).toBeCloseTo(top);
  await later.click();
  await expect.poll(() => grid.evaluate((el) => el.scrollLeft)).toBe(latest);
  await expect(later).toBeDisabled();
});

test("the audit grid keeps both signing edits on the same day and links to the leave", async ({ page }) => {
  await signIn(page, "rafiq");
  await page.goto("/leaves/leave-mahmud");
  await page.getByRole("tab", { name: /Cover plan/ }).click();
  for (const amount of ["60000", "70000"]) {
    await page
      .getByRole("button", { name: /^Change/ })
      .first()
      .click();
    await page.getByLabel("Signing amount in taka").fill(amount);
    await page.getByRole("button", { name: "Save" }).click();
    await expect(
      page.getByText(new RegExp("Signs up to Tk " + Number(amount).toLocaleString("en-US"))),
    ).toBeVisible();
  }
  await page.goto("/audit");
  await page.getByRole("button", { name: /2 events.*for Mahmud Hasan/ }).click();
  const details = page.getByRole("dialog");
  await expect(details.getByText(/60,000/)).toBeVisible();
  await expect(details.getByText(/70,000/)).toBeVisible();
  await details.getByRole("link", { name: "Open leave" }).first().click();
  await expect(page).toHaveURL(/leave-mahmud$/);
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
  await expect(tables).toHaveCount(5);
  for (const region of await tables.all()) {
    await region.focus();
    await expect(region).toBeFocused();
    await page.keyboard.press("ArrowRight");
    await expect.poll(() => region.evaluate((el) => el.scrollLeft)).toBeGreaterThan(0);
  }
});

// Going back to sign-in with the browser's Back button must give a usable button again.
test("the sign-in button works again after going back", async ({ page }) => {
  await page.goto("/sign-in?user=nusrat");
  await page.getByLabel("Password").fill(PASSWORD);
  const button = page.getByRole("button", { name: /sign in/i });
  await button.click();
  await page.waitForURL((u) => !u.pathname.startsWith("/sign-in"));
  await page.goBack();
  await expect(page).toHaveURL(/\/sign-in/);
  await expect(button).toBeEnabled();
});

test("the return is settled by two people: a proposal, a dispute, a new proposal, an agreement", async ({
  page,
}) => {
  const open = async (username: string) => {
    await signIn(page, username);
    await page.goto("/leaves/leave-imran?stage=return");
    return page.getByRole("listitem").filter({
      has: page.getByRole("heading", { name: "Field visits to sub-grantee offices" }),
    });
  };
  const signOut = () => page.evaluate(() => localStorage.clear());

  let duty = await open("rafiq");
  await duty.getByRole("button", { name: /Propose something else|Change the proposal/ }).click();
  await duty.getByLabel("Stays with a colleague").check();
  await duty.getByLabel("Why, so Imran can decide").fill("The visits work well with one person.");
  await duty.getByRole("button", { name: "Send to Imran" }).click();
  await expect(duty.getByText(/has not agreed/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Close the leave" })).toBeDisabled();
  await signOut();

  duty = await open("imran");
  await duty.getByRole("button", { name: "Something is wrong" }).click();
  await duty.getByLabel("What is wrong?").fill("I want the visits back.");
  await duty.getByRole("button", { name: "Send to Rafiq Ahmed" }).click();
  await expect(duty.getByText("Imran disputes this: I want the visits back.")).toBeVisible();
  await signOut();

  duty = await open("rafiq");
  await expect(page.getByRole("button", { name: "Close the leave" })).toBeDisabled();
  await duty.getByRole("button", { name: "Change the proposal" }).click();
  await duty.getByLabel("Returns, done differently").check();
  await duty.getByLabel("Why, so Imran can decide").fill("Two offices a month instead of four.");
  await duty.getByRole("button", { name: "Send to Imran" }).click();
  await expect(duty.getByText(/has not answered/)).toBeVisible();
  await signOut();

  duty = await open("imran");
  await duty.getByRole("button", { name: "I agree to the change" }).click();
  await expect(duty.getByText("Imran agreed.")).toBeVisible();
  await signOut();

  await open("rafiq");
  await page.getByRole("button", { name: "Close the leave" }).click();
  await expect(page.getByRole("button", { name: "Leave closed" })).toBeVisible();
});

test("a longer leave: the added days wait for approval with the same colleagues", async ({ page }) => {
  await signIn(page, "rafiq");
  await page.goto("/leaves/leave-farhana?stage=during");
  const last = page.getByLabel("Last day");
  const end = new Date(`${await last.inputValue()}T00:00:00Z`);
  end.setUTCDate(end.getUTCDate() + 21);
  await last.fill(end.toISOString().slice(0, 10));
  await page.getByRole("button", { name: "Change the last day" }).click();
  await expect(page.getByRole("button", { name: "Change the last day" })).toBeDisabled();
  await page.getByRole("tab", { name: /Cover plan/ }).click();
  await expect(
    page.getByText("The leave was extended. The same colleague is proposed.").first(),
  ).toBeVisible();
});

test("a return prepared early: the last days stay open and the leave closes only when they are back", async ({
  page,
}) => {
  await signIn(page, "rafiq");
  // The test before this one made the leave longer. End it in five days and decide the open change.
  await page.goto("/leaves/leave-farhana?stage=during");
  await page.getByRole("button", { name: "Reject" }).first().click();
  await expect(page.getByRole("button", { name: "Reject" })).toHaveCount(0);
  const soon = new Date(Date.now() + 5 * 86_400_000).toISOString().slice(0, 10);
  await page.getByLabel("Last day").fill(soon);
  await page.getByRole("button", { name: "Change the last day" }).click();
  await expect(page.getByRole("button", { name: "Change the last day" })).toBeDisabled();

  await page.getByRole("tab", { name: /At return/ }).click();
  await page.getByRole("button", { name: "Open the return check" }).click();
  await expect(page.getByText(/Farhana is away until/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Close the leave" })).toBeDisabled();
  await expect(page.getByText(/the leave can close from/)).toBeVisible();

  // Cover and the last day still work.
  await page.getByRole("tab", { name: /During leave/ }).click();
  await expect(page.getByLabel("What changed?")).toBeVisible();
  await expect(page.getByLabel("Last day")).toBeVisible();

  // The demo date is marked, and closing under it is allowed.
  await page.getByRole("tab", { name: /At return/ }).click();
  await page.getByRole("button", { name: "Jump to the return day (demo)" }).click();
  await expect(page.getByText(/This leave is shown as if today were/)).toBeVisible();
  await page.getByRole("button", { name: "Close the leave" }).click();
  await expect(page.getByRole("button", { name: "Leave closed" })).toBeVisible();
});

// The recorded reading says Karim can no longer do the first duty, which Karim does not hold.
test("a report that would move nothing is held until the manager corrects it", async ({ page }) => {
  await signIn(page, "rafiq");
  await page.goto("/leaves/leave-farhana?stage=during");
  const said = "The reconciliation is done in the new bank portal.";
  await page.getByLabel("What changed?").fill(said);
  await page.getByRole("button", { name: "Report a change" }).click();
  const report = page.getByRole("listitem").filter({ hasText: said });
  await expect(report.getByText(/does not cover this responsibility/)).toBeVisible();
  await expect(report.getByRole("button", { name: "Approve and update the plan" })).toBeDisabled();

  const fix = report.getByRole("form", { name: "Correct this report" });
  await fix.getByLabel("What kind of change").selectOption({ label: "Duty changed" });
  await fix.getByLabel("Responsibility").selectOption({ label: "Bank reconciliation, operating account" });
  await fix.getByLabel("In one sentence").fill("The reconciliation moved to the new bank portal.");
  await fix.getByRole("button", { name: "Save correction" }).click();
  await expect(report.getByText("Chosen by Rafiq Ahmed.")).toBeVisible();
  await expect(report.getByText(said)).toBeVisible(); // the reported words are kept
  await report.getByRole("button", { name: "Approve for the return check" }).click();
  await expect(report.getByText("Approved", { exact: true })).toBeVisible();

  await page.goto("/audit");
  await page.getByRole("button", { name: /View all .*Farhana Islam/ }).click();
  const events = page.getByRole("dialog");
  await expect(events.getByText("Change corrected", { exact: true })).toBeVisible();
  await expect(events).not.toContainText(/return\.|change\.|leave\./);
});

test("replies prepared in advance are never shown as live, and unsent words survive a reload", async ({
  page,
}) => {
  await signIn(page, "rafiq");
  await page.goto("/leaves/leave-farhana?stage=during");
  await expect(page.getByRole("banner").getByText("Prepared replies, not live AI")).toBeVisible();
  await page.getByLabel("What changed?").fill("Half a sentence about the bank");
  await page.reload();
  await expect(page.getByLabel("What changed?")).toHaveValue("Half a sentence about the bank");
});

test("a sleeping server is explained while the page waits", async ({ page }) => {
  await page.route("**/api/v1/personas", async (route) => {
    await new Promise((done) => setTimeout(done, 7_000));
    await route.continue();
  });
  await page.goto("/sign-in");
  await expect(page.getByText(/Starting the server/)).toBeVisible({ timeout: 7_000 });
  await expect(page.getByText(/Starting the server/)).toHaveCount(0, { timeout: 10_000 });
});

// --- the judge experience --------------------------------------------------------------------------

test("on a phone the calendar opens with today in view, not at the earliest month", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await signIn(page, "rafiq");
  await page.goto("/");
  const today = page.getByText("Today", { exact: true });
  await expect(today).toBeVisible();
  const scroller = page.locator(".overflow-x-auto").filter({ has: today });
  await expect
    .poll(async () => {
      const t = await today.boundingBox();
      const s = await scroller.boundingBox();
      if (!t || !s) return false;
      // inside the visible part of the timeline, to the right of the pinned name column
      return t.x > s.x + 150 && t.x + t.width < s.x + s.width;
    })
    .toBe(true);
  expect(await scroller.evaluate((el) => el.scrollLeft)).toBeGreaterThan(0);
});

test("the guided tour walks the real screens, switches accounts, types a sentence and can be ended", async ({
  page,
}) => {
  await page.goto("/sign-in");
  await page.getByRole("button", { name: /Try the live app/ }).click();
  const tour = page.getByRole("region", { name: "Guided tour" });
  await expect(tour).toContainText("step 1 of 8");
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();

  await tour.getByRole("button", { name: "Next step" }).click(); // Nusrat's interview
  await expect(tour).toContainText("step 2 of 8");
  await expect(page).toHaveURL(/leave-nusrat\?stage=map/);
  await expect(page.getByRole("button", { name: "Start the interview" })).toBeVisible();

  for (const step of [3, 4, 5, 6]) {
    await tour.getByRole("button", { name: "Next step" }).click();
    await expect(tour).toContainText(`step ${step} of 8`);
  }
  // Step 5 is Rafiq asking the handover on Farhana's leave.
  await tour.getByRole("button", { name: "Back" }).click();
  await expect(tour).toContainText("step 5 of 8");
  await expect(page).toHaveURL(/leave-farhana\?stage=during/);
  await tour.getByRole("button", { name: "Type it for me" }).click();
  await expect(page.getByLabel(/Ask the handover|question/i).first()).toHaveValue(
    "When is the monthly payroll run?",
  );

  // Hidden to one line, then ended; it stays ended after a reload.
  await tour.getByRole("button", { name: "Hide the tour text" }).click();
  await expect(tour.getByText("Type it for me")).toHaveCount(0);
  await page.keyboard.press("Escape");
  await expect(tour).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole("region", { name: "Guided tour" })).toHaveCount(0);
});

test("the tour can be started from the sidebar and ended at any step", async ({ page }) => {
  await signIn(page, "farzana");
  await page.getByRole("button", { name: "Practice on shared data" }).click();
  const tour = page.getByRole("region", { name: "Guided tour" });
  await expect(tour).toContainText("step 1 of 8");
  // Step 1 is Rafiq's, so starting it signs in as Rafiq. Check where it settles, not the short
  // moment before the sign-in answers.
  await expect(tour).toContainText("You are Rafiq Ahmed");
  await tour.getByRole("button", { name: "End tour" }).click();
  await expect(tour).toHaveCount(0);
});

test("Return Guard shows then, now and who holds it, and the employee's decision clears it", async ({
  page,
}) => {
  await signIn(page, "rafiq");
  // The return opens once the waiting change is decided, so the employee sees what really changed.
  await page.goto("/leaves/leave-farhana?stage=during");
  await page.getByRole("button", { name: "Reject" }).click();
  await expect(page.getByRole("button", { name: "Reject" })).toHaveCount(0);
  await page.goto("/leaves/leave-farhana?stage=return");
  await page.getByRole("button", { name: "Jump to the return day (demo)" }).click();
  const guard = page.getByRole("heading", {
    name: /Return Guard: \d+ dut(y is|ies are) waiting for Farhana/,
  });
  await expect(guard).toBeVisible();
  await expect(page.getByText("Then", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("Now", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("Held by", { exact: true }).first()).toBeVisible();
  await expect(page.getByText(/Farhana has not (agreed|answered)/).first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Close the leave" })).toBeDisabled();
  await expect(page.getByText(/Waiting for Farhana/)).toBeVisible(); // why it cannot close
  await page.evaluate(() => localStorage.clear());

  await signIn(page, "farhana");
  await page.goto("/leaves/leave-farhana?stage=return");
  await expect(page.getByRole("heading", { name: /Return Guard: \d+ dut/ })).toBeVisible();
  for (let i = 0; i < 6; i++) {
    const answer = page.getByRole("button", { name: /Return it to me|I agree/ }).first();
    if (!(await answer.isVisible().catch(() => false))) break;
    await answer.click();
    await page.waitForTimeout(400);
  }
  await expect(page.getByRole("heading", { name: "Return Guard: nothing is waiting" })).toBeVisible();
});

test("Imran's recorded change reaches his return check and the explanation", async ({ page }) => {
  await signIn(page, "imran");
  await page.goto("/leaves/leave-imran?stage=return");
  const expense = page.getByRole("listitem").filter({
    has: page.getByRole("heading", { name: "Sub-grantee expense checks" }),
  });
  await expect(expense).toContainText("expense sheets on the 5th, not the 1st");
  await page.getByRole("button", { name: "Explain" }).click();
  await expect(page.getByText(/expense sheets on the 5th/).first()).toBeVisible();
});

test("a disabled action says why", async ({ page }) => {
  await page.goto("/sign-in");
  await expect(page.getByRole("button", { name: /^Sign in/ })).toBeDisabled();
  await expect(page.getByRole("note").filter({ hasText: /Enter a username and a password/ })).toBeVisible();

  await signIn(page, "rafiq");
  await page.goto("/leaves/new");
  await expect(page.getByRole("button", { name: /Create leave/ })).toBeDisabled();
  await expect(page.getByText("Choose who is going on leave first.")).toBeVisible();

  await page.goto("/leaves/leave-farhana?stage=during");
  const change = page.getByRole("button", { name: /Change the last day/ });
  await expect(change).toBeDisabled();
  await expect(page.getByText(/The last day is already/)).toBeVisible();
});

for (const [width, height] of [
  [1280, 720],
  [1366, 768],
  [1920, 1080],
]) {
  test(`the tour and the main screens fit a projector at ${width} by ${height}`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.goto("/sign-in");
    await page.getByRole("button", { name: /Try the live app/ }).click();
    await expect(page.getByRole("region", { name: "Guided tour" })).toBeVisible();
    for (const path of ["/", "/leaves/leave-nusrat?stage=cover", "/leaves/leave-farhana?stage=during"]) {
      await page.goto(path);
      await expect(page.getByRole("region", { name: "Guided tour" })).toBeVisible();
      await expect
        .poll(() => page.evaluate(() => document.documentElement.scrollWidth), { message: path })
        .toBeLessThanOrEqual(width);
      // the tour leaves most of the screen to the work
      const bar = await page.getByRole("region", { name: "Guided tour" }).boundingBox();
      expect(bar?.height ?? 0).toBeLessThan(height * 0.25);
    }
  });
}
