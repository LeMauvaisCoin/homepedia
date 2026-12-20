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
    "Choisir un territoire",
    "Lire la carte",
    "Comparer des territoires",
    "Consulter la source",
    "Partager la sélection",
  ]) {
    await expect(page.getByRole("dialog").getByRole("heading")).toHaveText(
      title,
    );
    await expect(
      page
        .getByRole("dialog")
        .getByRole("button", { name: /Suivant|Terminer/ }),
    ).toBeFocused();

    await expect(page.getByRole("dialog")).toBeInViewport({ ratio: 1 });

    if (title !== "Partager la sélection")
      await page.keyboard.press("ArrowRight");
  }

  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(trigger).toBeFocused();
  await trigger.click();
  await expect(page.getByRole("dialog").getByRole("heading")).toHaveText(
    "Choisir un territoire",
  );
});
