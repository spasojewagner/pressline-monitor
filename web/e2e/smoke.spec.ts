import { test, expect } from "@playwright/test";
test("production, tooling, quality and grounded assistant", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Open dashboard" }).click();
  await expect(
    page.getByRole("heading", { name: "Plant overview" }),
  ).toBeVisible();
  await expect(
    page.getByText("Transfer press 1600 t", { exact: true }),
  ).toBeVisible();
  await expect(page.getByText("PLANT OEE", { exact: true })).toBeVisible();
  await expect(page.locator(".recharts-surface").first()).toBeVisible();
  await page.screenshot({ path: "../artifacts/overview.png", fullPage: true });
  await page.getByRole("button", { name: "Dies & tooling" }).click();
  await expect(
    page.getByRole("heading", { name: "Tooling register" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Data quality", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Rejections by rule" }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Ask assistant", exact: true })
    .click();
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Ask assistant" })
    .click();
  await expect(page.getByText("Tool used: lowest_oee")).toBeVisible();
  await page.getByRole("button", { name: "Close assistant" }).click();
  await page
    .getByRole("button", { name: "Work orders", exact: false })
    .first()
    .click();
  await expect(
    page.getByRole("heading", { name: "Maintenance queue" }),
  ).toBeVisible();
  const approve = page
    .getByRole("button", { name: "Approve", exact: true })
    .first();
  if (await approve.count()) await expect(approve).toBeDisabled();
});
test("mobile overview has no horizontal overflow", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.getByRole("button", { name: "Open dashboard" }).click();
  await expect(
    page.getByRole("heading", { name: "Production lines" }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBeTruthy();
  await expect(page.locator(".recharts-surface").first()).toBeVisible();
  await page.screenshot({ path: "../artifacts/mobile.png", fullPage: true });
});
