import { expect, test, type Page } from "@playwright/test";

// A previous suite may have closed the returning leave. Only reset the dedicated test API.
test.beforeAll(async ({ request, baseURL }) => {
  if (baseURL !== "http://localhost:3011") return;
  const api = "http://localhost:8011/api/v1";
  const session = await request.post(api + "/session", {
    data: { username: "farzana", password: "shetu-demo-2026" },
  });
  const { token } = await session.json();
  const reset = await request.post(api + "/demo/reset", { headers: { Authorization: "Bearer " + token } });
  expect(reset.status()).toBe(204);
});

async function overview(page: Page) {
  await page.goto("/sign-in");
  await page
    .getByRole("option", { name: /Rafiq Ahmed/ })
    .first()
    .click();
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.waitForURL((u) => !u.pathname.startsWith("/sign-in"));
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
}

test("Overview metrics open the counted records and link to the correct leave stage", async ({ page }) => {
  await overview(page);
  const attention = page.getByRole("heading", { name: "Needs your attention" }).locator("..");
  await expect(attention).toHaveCSS("background-color", "rgb(241, 201, 167)");
  await expect(attention.locator("..")).toHaveCSS("border-top-color", "rgb(229, 171, 125)");
  for (const [label, example, target] of [
    ["On leave", "Farhana Islam", "/leaves/leave-farhana"],
    ["Starting within 60 days", "Nusrat Jahan", "/leaves/leave-nusrat"],
    ["Plans awaiting approval", "Mahmud Hasan", "/leaves/leave-mahmud?stage=cover"],
    ["Cover assignments", "Monthly payroll run", "/leaves/leave-farhana?stage=cover"],
  ]) {
    const card = page.getByRole("button", { name: new RegExp("^" + label) });
    await expect(card).toBeEnabled();
    const count = Number((await card.innerText()).match(/\d+$/)?.[0]);
    if (label === "Cover assignments") await page.setViewportSize({ width: 360, height: 740 });
    const icon = await card.locator("svg").last().boundingBox();
    expect(icon!.width).toBe(icon!.height);
    await card.press("Enter");
    const dialog = page.getByRole("dialog", { name: label });
    await expect(dialog.getByRole("link")).toHaveCount(count);
    const record = dialog.getByRole("link").filter({ hasText: example });
    await expect(record).toHaveAttribute("href", target);
    if (label === "Cover assignments") {
      await expect(record).toContainText("Nabila Rahman");
      await expect(record).toContainText("Farhana Islam");
      expect(await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(true);
      await record.click();
      await expect(page).toHaveURL(target);
    } else {
      await page.keyboard.press("Escape");
      await expect(card).toBeFocused();
    }
  }
});

test("the 60-day window includes the last local day and excludes past and later starts", async ({ page }) => {
  await page.clock.setFixedTime(new Date(2026, 11, 16, 0, 30));
  let laterStart = "2026-12-15";
  await page.route(/\/api\/v1\/leaves\/leave-(nusrat|mahmud)$/, async (route) => {
    const response = await route.fetch();
    const leave = await response.json();
    leave.starts_on = leave.id === "leave-nusrat" ? "2027-02-14" : laterStart;
    await route.fulfill({ response, json: leave });
  });
  await overview(page);
  for (const start of ["2026-12-15", "2027-02-15"]) {
    laterStart = start;
    await page.reload();
    await page.getByRole("button", { name: "Starting within 60 days 1" }).click();
    const dialog = page.getByRole("dialog", { name: /Starting within/ });
    await expect(dialog.getByRole("link")).toContainText("Nusrat Jahan");
    await expect(dialog).toContainText("14 Feb 2027");
  }
});

test("empty Overview metrics explain the zero count without a dead link", async ({ page }) => {
  await page.route("**/api/v1/leaves", (route) => route.fulfill({ json: [] }));
  await overview(page);
  await page.getByRole("button", { name: "On leave 0" }).click();
  const dialog = page.getByRole("dialog", { name: /On leave/ });
  await expect(dialog).toContainText("There are no active leaves.");
  await expect(dialog.getByRole("link")).toHaveCount(0);
  await dialog.getByRole("button", { name: "Close" }).click();
  await expect(dialog).toBeHidden();
});

const statuses = [
  ["Closed", "rgb(187, 210, 191)", "rgb(212, 229, 217)", 1],
  ["Returning", "rgb(241, 220, 160)", "rgb(248, 234, 196)", 1],
  ["On leave", "rgb(234, 198, 208)", "rgb(244, 220, 226)", 1],
  ["Planning", "rgb(241, 201, 167)", "rgb(248, 223, 201)", 2],
] as const;

async function checkCards(page: Page) {
  for (const [status, outer, inner, count] of statuses) {
    const cards = page
      .getByRole("listitem")
      .filter({ has: page.getByRole("link", { name: /Open leave for/ }) })
      .filter({
        has: page.getByText(status, { exact: true }),
      });
    await expect(cards).toHaveCount(count);
    for (const card of await cards.all()) {
      await expect(card).toHaveCSS("background-color", outer);
      await expect(card.getByRole("img", { name: /Before leave/ }).locator("..")).toHaveCSS(
        "background-color",
        inner,
      );
    }
  }
}

test("calendar, list, directory and leave details agree on status and destination", async ({ page }) => {
  await overview(page);
  const nav = page.getByRole("navigation", { name: "Workspace" });
  for (const [status, , inner, count] of statuses) {
    const bars = page.getByRole("link", { name: new RegExp(", " + status + ",") });
    await expect(bars).toHaveCount(count);
    for (const bar of await bars.all()) {
      await expect(bar).toHaveCSS("background-color", inner);
      const employee = bar.locator("xpath=ancestor::li").getByRole("link").first();
      await expect(employee).toHaveAttribute("href", (await bar.getAttribute("href"))!);
    }
  }
  await page.getByRole("link", { name: "View all leaves" }).click();
  await expect(page).toHaveURL("/leaves");
  const imran = page.getByRole("row").filter({ hasText: "Imran Kabir" });
  await expect(imran).toContainText("Returning");
  await imran.click();
  await expect(page).toHaveURL("/leaves/leave-imran");
  await expect(page.getByRole("heading", { level: 1, name: "Imran Kabir" })).toBeVisible();
  await expect(page.getByText("Returning", { exact: true }).filter({ visible: true })).toHaveCSS(
    "background-color",
    statuses[1][2],
  );
  await nav.getByRole("link", { name: "People" }).click();
  await expect(imran).toContainText("Returning");
  await expect(imran).not.toContainText("On leave");
  await expect(page.getByRole("row").filter({ hasText: "Farhana Islam" })).toContainText("On leave");
});

test("both lists use fixed status colors even after filtering on a phone", async ({ page }) => {
  await overview(page);
  await checkCards(page);
  await expect(page.getByRole("button", { name: "Card colors" })).toHaveCount(0);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/leaves");
  await page.getByRole("button", { name: "Cards", exact: true }).click();
  await checkCards(page);
  await expect(page.getByRole("button", { name: "Card colors" })).toHaveCount(0);
  await page.getByRole("tab", { name: /Planning/ }).click();
  const links = page.getByRole("link", { name: /Open leave for/ });
  await expect(links).toHaveCount(2);
  await links.first().click();
  await expect(page).toHaveURL(/leaves\/leave-/);
});

test("only Leaves switches between a compact list and detailed cards without losing the filter", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await overview(page);
  const switcher = page.getByRole("group", { name: "Leave view" });
  await expect(switcher).toHaveCount(0);
  await page.goto("/leaves");
  const list = switcher.getByRole("button", { name: "List" });
  const cards = switcher.getByRole("button", { name: "Cards" });
  await expect(list).toHaveAttribute("aria-pressed", "true");
  const table = page.getByRole("table", { name: "Leaves" });
  const records = table.getByRole("row").filter({ has: page.getByRole("link", { name: /Open leave for/ }) });
  await expect(table.getByRole("columnheader")).toHaveText([
    "Employee",
    "Status",
    "Leave dates",
    "Current stage",
    "Manager",
  ]);
  await expect(records).toHaveCount(5);
  await expect(records.last()).toBeInViewport({ ratio: 1 });
  await expect(table.getByRole("columnheader").first()).toHaveCSS("padding", "6px 12px");
  await expect(records.first().getByRole("cell").first()).toHaveCSS("padding", "6px 12px");
  expect((await records.first().boundingBox())!.height).toBeLessThan(80);
  for (const [status, , inner, count] of statuses) {
    const labels = table.getByText(status, { exact: true });
    await expect(labels).toHaveCount(count);
    await expect(labels.first()).toHaveCSS("background-color", inner);
  }
  const filter = page.getByRole("tab", { name: /Planning/ });
  await filter.click();
  await expect(records).toHaveCount(2);
  await cards.press("Enter");
  await expect(cards).toHaveAttribute("aria-pressed", "true");
  await expect(filter).toHaveAttribute("aria-selected", "true");
  await expect(table).toHaveCount(0);
  await expect(page.getByRole("link", { name: /Open leave for/ })).toHaveCount(2);
  await expect(page.getByText("Open leave", { exact: true }).first()).toBeVisible();
  await list.click();
  await expect(records).toHaveCount(2);
  await expect(filter).toHaveAttribute("aria-selected", "true");
  await page.setViewportSize({ width: 320, height: 720 });
  await expect(list).toBeInViewport();
  await expect(cards).toBeInViewport();
  await expect(records.first()).toHaveCSS("padding", "6px 12px");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  const first = records.first();
  const destination = await first.getByRole("link").getAttribute("href");
  await first.click();
  await expect(page).toHaveURL(destination!);
});

test("directory and mandatory leave retain their desktop and mobile colors without a picker", async ({
  page,
}) => {
  await overview(page);
  for (const [path, color] of [
    ["/people", "rgb(216, 203, 234)"],
    ["/compliance", "rgb(197, 217, 232)"],
  ]) {
    await page.setViewportSize({ width: 1440, height: 1040 });
    await page.goto(path);
    await expect(page.getByRole("columnheader").first()).toHaveCSS("background-color", color);
    await expect(page.getByRole("button", { name: "Card colors" })).toHaveCount(0);
    await page.setViewportSize({ width: 390, height: 844 });
    await expect(page.locator(".roster-label").first()).toHaveCSS("background-color", color);
  }
});

test("audit log keeps its rose header and pinned dates and employees without a picker", async ({ page }) => {
  await overview(page);
  await page.goto("/audit");
  const region = page.getByRole("region", { name: "Audit activity by date" });
  const date = region.getByRole("columnheader").nth(1);
  const employee = region.getByRole("rowheader").first();
  await expect(page.locator("header").filter({ hasText: "Activity by employee" })).toHaveCSS(
    "background-color",
    "rgb(234, 198, 208)",
  );
  await expect(page.getByRole("button", { name: "Card colors" })).toHaveCount(0);
  await expect(date).toHaveCSS("background-color", "rgb(240, 213, 217)");
  await expect(date).toHaveCSS("position", "sticky");
  await expect(employee).toHaveCSS("position", "sticky");
  await region.getByRole("button").first().click();
  await expect(page.getByRole("dialog")).toBeVisible();
});
