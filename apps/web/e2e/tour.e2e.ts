import { expect, test } from "@playwright/test";

test("guides a keyboard user through the mobile explorer and restores focus", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  const trigger = page.getByRole("button", { name: "Visite guidée" });
  await trigger.focus();
  await page.keyboard.press("Enter");

  for (const title of [
    "Choisir une commune",
    "Lire la carte",
    "Comparer des communes",
    "Consulter la source",
    "Exporter la sélection",
  ]) {
    await expect(page.locator(".driver-popover-title")).toHaveText(title);
    await expect(page.locator(".driver-popover-next-btn")).toBeFocused();

    await page.evaluate(
      () =>
        new Promise<void>((ready) =>
          requestAnimationFrame(() => {
            requestAnimationFrame(() => ready());
          }),
        ),
    );

    if (title !== "Exporter la sélection")
      await page.keyboard.press("ArrowRight");
  }

  await page.keyboard.press("Escape");
  await expect(page.locator(".driver-popover")).toHaveCount(0);
  await expect(trigger).toBeFocused();
  await trigger.click();
  await expect(page.locator(".driver-popover-title")).toHaveText(
    "Choisir une commune",
  );
});
