import { expect, type Page, test } from "@playwright/test";

const SIZES = [
  [320, 568],
  [360, 800],
  [390, 844],
  [768, 1024],
  [1366, 768],
  [1920, 1080],
] as const;

const ENDINGS = [
  ["Return it to me", "took the bank"],
  ["I agree it stays", "agreed to leave"],
  ["Something is wrong", "challenged"],
] as const;

/**
 * Every line of text inside the highlight can be scrolled to a place where neither the top bar nor
 * the guide covers it, and none of it is cut off inside its own box.
 */
async function unreadable(page: Page) {
  return page.evaluate(() => {
    const scroller = document.querySelector<HTMLElement>('[data-testid="tour-scroller"]');
    const ring = document.querySelector<HTMLElement>('[data-testid="spotlight"]');
    const guide = document.querySelector<HTMLElement>('[role="dialog"]');
    if (!scroller || !ring || !guide) return ["missing scroller, highlight or guide"];
    const area = ring.getBoundingClientRect();
    const header = document.querySelector("header.sticky")?.getBoundingClientRect().height ?? 56;
    const inside = [...document.querySelectorAll<HTMLElement>("[inert] main *")].filter((el) => {
      const text =
        el.matches("textarea") || [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent?.trim());
      const r = el.getBoundingClientRect();
      return (
        text &&
        r.width > 2 &&
        r.height > 2 &&
        r.top >= area.top &&
        r.bottom <= area.bottom &&
        r.left >= area.left &&
        r.right <= area.right
      );
    });
    if (!inside.length) return ["nothing to read inside the highlight"];
    const start = scroller.scrollTop;
    const bad: string[] = [];
    for (const el of inside) {
      scroller.scrollTop += el.getBoundingClientRect().top - header - 8;
      const r = el.getBoundingClientRect();
      const g = guide.getBoundingClientRect();
      const bottom = r.left < g.right && r.right > g.left ? g.top : innerHeight;
      const name = (el.textContent || el.id).trim().slice(0, 40);
      if (r.top < header - 1 || r.bottom > bottom + 1) bad.push("covered: " + name);
      if (r.left < 0 || r.right > innerWidth) bad.push("off screen: " + name);
      const style = getComputedStyle(el);
      if (el.matches("textarea") && el.scrollHeight > el.clientHeight + 1) bad.push("cut off box: " + el.id);
      else if (style.overflowX !== "visible" && el.scrollWidth > el.clientWidth + 1)
        bad.push("cut off: " + name);
    }
    scroller.scrollTop = start;
    return bad;
  });
}

/** How many pixels of the guide's own text are hidden below its edge. */
const hiddenInGuide = (page: Page) =>
  page.locator("#coach-body").evaluate((el) => el.scrollHeight - el.clientHeight);

function watch(page: Page) {
  const api: string[] = [];
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("request", (r) => {
    if (r.method() !== "GET" || /\/api\/|\/healthz|:8011/.test(r.url())) api.push(r.url());
  });
  return { api, errors };
}

for (const [width, height] of SIZES) {
  test(`all steps and endings stay readable and isolated at ${width} by ${height}`, async ({ page }) => {
    test.setTimeout(120_000);
    await page.setViewportSize({ width, height });
    const seen = watch(page);
    await page.addInitScript(() => {
      localStorage.setItem("shetu.session", "existing.session");
      sessionStorage.setItem("shetu.draft.ask.leave-nusrat", "private draft");
    });
    await page.goto("/tour");
    const card = page.getByRole("dialog");
    const step = card.getByRole("combobox");
    const exit = card.getByRole("link", { name: "Exit" });
    for (let i = 0; i <= 13; i++) {
      await expect(step).toHaveValue(String(i));
      await expect(page.getByTestId("spotlight")).toBeVisible();
      await expect(exit).toBeInViewport({ ratio: 1 });
      await expect.soft.poll(() => unreadable(page), { message: `step ${i + 1}` }).toEqual([]);
      await expect.soft.poll(() => hiddenInGuide(page), { message: `guide ${i + 1}` }).toBeLessThanOrEqual(1);
      if (i === 2) await expect(page.locator("#answer")).toHaveValue(/Donor A/);
      if (i === 9) await expect(page.locator("#ask")).toHaveValue(/expenses/);
      if (i < 13) {
        await expect(card.getByTestId("tour-next")).toBeInViewport({ ratio: 1 });
        await card.getByTestId("tour-next").click();
      }
    }
    // All three choices are on screen together, without scrolling the guide.
    for (const [label] of ENDINGS) {
      await expect(card.getByRole("button", { name: label, exact: true })).toBeInViewport({ ratio: 1 });
    }
    await expect.soft.poll(() => hiddenInGuide(page), { message: "guide 14" }).toBeLessThanOrEqual(1);
    for (const [label, result] of ENDINGS) {
      const choice = card.getByRole("button", { name: label, exact: true });
      await choice.click();
      await expect(card).toContainText(result);
      await expect.soft.poll(() => unreadable(page), { message: `ending: ${label}` }).toEqual([]);
      await expect.soft
        .poll(() => hiddenInGuide(page), { message: `guide: ${label}` })
        .toBeLessThanOrEqual(1);
      for (const action of [
        card.getByRole("link", { name: "Try the live app" }),
        card.getByRole("button", { name: "Restart tour" }),
      ]) {
        await expect(action).toBeInViewport({ ratio: 1 });
      }
      await card.getByRole("button", { name: "Back", exact: true }).click();
    }
    await card.getByRole("button", { name: "Restart", exact: true }).click();
    await step.selectOption("14");
    await expect(card).toContainText("pending");
    await page.reload();
    await expect(card).toContainText("Meet Nusrat");
    expect(
      await page.evaluate(() => [
        localStorage.getItem("shetu.session"),
        sessionStorage.getItem("shetu.draft.ask.leave-nusrat"),
      ]),
    ).toEqual(["existing.session", "private draft"]);
    expect(seen.api).toEqual([]);
    expect(seen.errors).toEqual([]);
  });
}

test.describe("on a small touch screen", () => {
  test.use({ viewport: { width: 320, height: 568 }, hasTouch: true, isMobile: true });

  test("a swipe reads a tall highlight, a tap does not act, and the guide can be put away", async ({
    page,
  }) => {
    const seen = watch(page);
    await page.goto("/tour");
    const card = page.getByRole("dialog");
    await card.getByRole("combobox").selectOption("11");
    const scroller = page.getByTestId("tour-scroller");
    const top = () => scroller.evaluate((el) => el.scrollTop);
    const before = await top();
    // Raw finger events: Chrome's synthesized scroll gesture does nothing when headless.
    const touch = await page.context().newCDPSession(page);
    const finger = (type: "touchStart" | "touchMove" | "touchEnd", y?: number) =>
      touch.send("Input.dispatchTouchEvent", { type, touchPoints: y ? [{ x: 160, y }] : [] });
    await finger("touchStart", 220);
    for (let y = 200; y >= 70; y -= 15) await finger("touchMove", y);
    await finger("touchEnd");
    await expect.poll(top).toBeGreaterThan(before + 60);
    await page.touchscreen.tap(160, 150);
    await expect(card.getByRole("combobox")).toHaveValue("11");

    const tall = (await card.boundingBox())!.height;
    await card.getByRole("button", { name: "Hide text" }).click();
    await expect(card.getByText("A new template affects donor reporting.")).toBeHidden();
    expect((await card.boundingBox())!.height).toBeLessThan(tall - 60);
    await expect(card.getByRole("link", { name: "Exit" })).toBeInViewport({ ratio: 1 });
    await card.getByTestId("tour-next").click();
    await expect(card.getByRole("combobox")).toHaveValue("12");
    // It stays put away on the next step until the visitor asks for it back.
    await card.getByRole("button", { name: "Show text" }).click();
    await expect(card.getByRole("button", { name: "Hide text" })).toBeVisible();
    expect(seen.api).toEqual([]);
    expect(seen.errors).toEqual([]);
  });
});

test("the highlight and the mouse wheel work on a desktop, and Escape leaves", async ({ page }) => {
  await page.goto("/sign-in");
  await page.getByRole("link", { name: "Take the guided tour" }).click();
  const card = page.getByRole("dialog");
  await expect(card).toContainText("Meet Nusrat");
  await page.getByTestId("spotlight").getByRole("button").click();
  await expect(card.getByRole("combobox")).toHaveValue("1");
  const scroller = page.getByTestId("tour-scroller");
  await card.getByRole("combobox").selectOption("5");
  const before = await scroller.evaluate((el) => el.scrollTop);
  await page.mouse.move(400, 300);
  await page.mouse.wheel(0, 200);
  await expect.poll(() => scroller.evaluate((el) => el.scrollTop)).toBeGreaterThan(before);
  await page.keyboard.press("Escape");
  await expect(page).toHaveURL(/\/sign-in$/);
});

test("the two ways in are explained, and the live app opens only when asked", async ({ page }) => {
  const posts: string[] = [];
  page.on("request", (r) => r.method() === "POST" && posts.push(r.url()));
  await page.goto("/sign-in");
  await expect(page.getByRole("link", { name: "Take the guided tour" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Try the live app" })).toBeVisible();
  await expect(page.getByRole("main")).toContainText("prepared replies, not live AI");
  // The test server uses recorded replies, and the page must say so instead of promising a model.
  await expect(page.getByRole("main")).toContainText("This copy is set to prepared replies");

  await page.getByRole("link", { name: "Take the guided tour" }).click();
  await page.getByRole("dialog").getByRole("combobox").selectOption("14");
  await page.getByRole("link", { name: "Try the live app" }).click();
  await expect(page).toHaveURL(/\/sign-in\?from=tour$/);
  await expect(page.getByRole("button", { name: "Try the live app" })).toBeFocused();
  expect(posts).toEqual([]);
  expect(await page.evaluate(() => localStorage.getItem("shetu.session"))).toBeNull();

  await page.getByRole("button", { name: "Try the live app" }).click();
  await expect(page.getByRole("region", { name: "Guided tour" })).toContainText("step 1 of 8");
});

test("a visitor who opened the tour from the live app is offered the way back", async ({ page }) => {
  await page.goto("/tour?from=workspace");
  const card = page.getByRole("dialog");
  await card.getByRole("combobox").selectOption("14");
  await expect(card.getByRole("link", { name: "Back to the live app" })).toHaveAttribute("href", "/");
});

test("a live model is described as live on the sign-in page", async ({ page }) => {
  await page.route("**/healthz", (route) =>
    route.fulfill({
      json: { status: "ok", ai_provider: "groq", database: "ok" },
      headers: { "access-control-allow-origin": "*" },
    }),
  );
  await page.goto("/sign-in");
  await expect(page.getByRole("main")).toContainText("with live AI");
  await expect(page.getByRole("main")).not.toContainText("This copy is set to prepared replies");
});
