import { expect, test } from "@playwright/test";
for (const width of [1440, 390]) {
  test("in-app sample data and highlights stay isolated at " + width, async ({ page }) => {
    test.setTimeout(60000);
    await page.setViewportSize({ width, height: width === 390 ? 844 : 900 });
    const api: string[] = [];
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("request", (r) => {
      if (r.method() !== "GET" || /\/api\/|\/healthz|:8011/.test(r.url())) api.push(r.url());
    });
    await page.addInitScript(() => {
      localStorage.setItem("shetu.session", "existing.session");
      sessionStorage.setItem("shetu.draft.ask.leave-nusrat", "private draft");
    });
    await page.goto("/tour");
    const card = page.getByRole("dialog");
    const spot = page.getByTestId("spotlight");
    for (let i = 0; i <= 13; i++) {
      await expect(card.getByRole("combobox")).toHaveValue(String(i));
      await expect(spot).toBeVisible();
      const box = await spot.boundingBox(),
        guide = await card.boundingBox();
      if (!box || !guide) throw Error("Missing spotlight");
      expect(box.height).toBeGreaterThan(15);
      expect(box.x + box.width).toBeLessThanOrEqual(width);
      expect(guide.x + guide.width).toBeLessThanOrEqual(width);
      expect(
        box.y + box.height <= guide.y ||
          guide.y + guide.height <= box.y ||
          box.x + box.width <= guide.x ||
          guide.x + guide.width <= box.x,
      ).toBeTruthy();
      if (i === 2) await expect(page.locator("#answer")).toHaveValue(/Donor A/);
      if (i === 9) await expect(page.locator("#ask")).toHaveValue(/expenses/);
      if (i < 13) await spot.locator("button").click({ timeout: 3000 });
    }
    await spot.locator('[data-choice="return"]').click({ timeout: 3000 });
    await expect(card).toContainText("took the bank");
    await card.getByRole("button", { name: "Back", exact: true }).click();
    for (const [label, result] of [
      ["Return it to me", "took the bank"],
      ["I agree it stays", "agreed to leave"],
      ["Something is wrong", "challenged"],
    ]) {
      await card.getByRole("button", { name: label, exact: true }).click();
      await expect(card).toContainText(result);
      await card.getByRole("button", { name: "Back", exact: true }).click();
    }
    await card.getByRole("button", { name: "Restart", exact: true }).click();
    await card.getByRole("combobox").selectOption("14");
    await expect(card).toContainText("pending");
    await page.reload();
    await expect(card).toContainText("Meet Nusrat");
    expect(
      await page.evaluate(() => [
        localStorage.getItem("shetu.session"),
        sessionStorage.getItem("shetu.draft.ask.leave-nusrat"),
      ]),
    ).toEqual(["existing.session", "private draft"]);
    expect(api).toEqual([]);
    expect(errors).toEqual([]);
  });
}
test("sign-in links to the isolated tour and Escape exits", async ({ page }) => {
  await page.goto("/sign-in");
  await page.getByRole("link", { name: /Take the guided tour/ }).click();
  await expect(page.getByRole("dialog")).toContainText("Meet Nusrat");
  await page.keyboard.press("Escape");
  await expect(page).toHaveURL(/\/sign-in$/);
});
