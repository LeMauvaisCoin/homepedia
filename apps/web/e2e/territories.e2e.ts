import { expect, test } from "@playwright/test";

test("shows the example communes served by the API", async ({ page }) => {
  await page.goto("/");

  await expect(
    page.getByRole("button", { name: "Annecy", exact: true }),
  ).toBeVisible();
  await expect(page.getByText("01053", { exact: true })).toBeVisible();
  await expect(page.getByText("12 communes · Page 1 sur 3")).toBeVisible();
});

test("restores a commune search and department filter from the URL", async ({
  page,
}) => {
  await page.goto("/");
  await page
    .getByRole("searchbox", { name: "Rechercher une commune" })
    .fill("lyon");
  await page
    .getByRole("combobox", { name: "Département", exact: true })
    .selectOption("69");

  await expect(page).toHaveURL(/q=lyon/);
  await expect(page).toHaveURL(/department=%2269%22/);
  await expect(page.getByText("1 commune", { exact: true })).toBeVisible();

  await page.reload();

  await expect(
    page.getByRole("button", { name: "Lyon", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Annecy", exact: true }),
  ).toBeHidden();
  await expect(
    page.getByRole("combobox", { name: "Département", exact: true }),
  ).toHaveValue("69");
});

test("paginates on the server and follows the browser history", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Suivant" }).click();

  await expect(page).toHaveURL(/page=2/);
  await expect(
    page.getByRole("button", { name: "Grenoble", exact: true }),
  ).toBeVisible();

  await page.goBack();

  await expect(
    page.getByRole("button", { name: "Annecy", exact: true }),
  ).toBeVisible();
});

test("shares the map selection and restores two communes in a comparison", async ({
  page,
}) => {
  await page.goto("/");

  const mapMarker = page.getByRole("button", {
    name: "Sélectionner Bourg-en-Bresse sur la carte",
  });

  const result = page.getByRole("button", {
    name: "Bourg-en-Bresse",
    exact: true,
  });

  await result.click();

  await expect(mapMarker).toHaveAttribute("aria-pressed", "true");
  await expect(page).toHaveURL(/selected=01053/);
  await page.getByRole("button", { name: "Zoom avant" }).click();
  await page.getByRole("button", { name: "Recentrer" }).click();
  await mapMarker.click();
  await expect(result).toHaveAttribute("aria-pressed", "false");

  await page.getByRole("button", { name: "Comparer Bourg-en-Bresse" }).click();
  await page.getByRole("button", { name: "Comparer Annecy" }).click();
  await page.getByRole("link", { name: "Comparer 2/4" }).click();

  await expect(
    page.getByRole("table", { name: "Indicateurs de ventes comparés" }),
  ).toBeVisible();
  await page.reload();
  await expect(
    page.getByRole("button", { name: "Retirer Bourg-en-Bresse" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Retirer Bourg-en-Bresse" }).click();
  await expect(
    page.getByText("Ajoutez de deux à quatre communes depuis la liste."),
  ).toBeVisible();
});

test("keeps the map and results usable on mobile when a search has no matches", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/?q=commune-inexistante");

  await expect(
    page.getByText("Aucune commune ne correspond à ces filtres."),
  ).toBeVisible();
  await expect(
    page.getByText("Aucune commune à placer sur la carte."),
  ).toBeVisible();

  await page.getByRole("button", { name: "Effacer la recherche" }).click();
  await expect(
    page.getByRole("button", { name: "Annecy", exact: true }),
  ).toBeVisible();
});

test("shows loading and recovers after the commune API fails", async ({
  page,
}) => {
  const request = "**/v1/territories?*";
  const failure = Promise.withResolvers<void>();

  await page.route(request, async (route) => {
    await failure.promise;
    await route.abort();
  });
  await page.goto("/");
  await expect(page.getByText("Recherche des communes…")).toBeVisible();

  failure.resolve();
  await expect(
    page.getByText("La liste des communes est indisponible."),
  ).toBeVisible();
  await expect(
    page.getByText("Les communes de la carte sont indisponibles."),
  ).toBeVisible();

  await page.unroute(request);
  await page.getByRole("button", { name: "Réessayer" }).click();
  await expect(
    page.getByRole("button", { name: "Annecy", exact: true }),
  ).toBeVisible();
});
