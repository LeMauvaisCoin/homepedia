import { expect, test } from "@playwright/test";

test("shows the example communes served by the API", async ({ page }) => {
  await page.goto("/");

  await expect(
    page.getByRole("button", { name: "Annecy", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Bourg-en-Bresse", exact: true }),
  ).toHaveAccessibleDescription(/INSEE 01053/);
  await expect(page.getByText(/12 communes · Non publié/)).toBeVisible();
});

test("restores a commune search and department filter from the URL", async ({
  page,
}) => {
  await page.goto("/");
  await page
    .getByRole("combobox", { name: "Rechercher un territoire" })
    .fill("lyon");
  await page.getByRole("button", { name: "Filtres" }).click();
  await page
    .getByRole("combobox", { name: "Département", exact: true })
    .click();
  await page.getByRole("option", { name: "69", exact: true }).click();
  await page.keyboard.press("Escape");

  await expect(page).toHaveURL(/q=lyon/);
  await expect(page).toHaveURL(/department=%2269%22/);
  await expect(page.getByText(/^1 commune ·/)).toBeVisible();

  await page.reload();

  await expect(
    page.getByRole("button", { name: "Lyon", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Annecy", exact: true }),
  ).toBeHidden();
  await page.getByRole("button", { name: "Filtres" }).click();
  await expect(
    page.getByRole("combobox", { name: "Département", exact: true }),
  ).toHaveText("69");
});

test("applies and resets filters in a compact non-modal popover on mobile", async ({
  page,
}) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/?theme=rents");
  const trigger = page.getByRole("button", { name: "Filtres", exact: true });
  const menu = page.getByRole("dialog", { name: "Filtres" });
  await trigger.click();
  await expect(menu).toBeInViewport({ ratio: 1 });
  await expect(
    page.getByRole("combobox", { name: "Rechercher un territoire" }),
  ).toBeVisible();
  const bounds = await menu.boundingBox();
  expect(bounds?.height).toBeLessThan(400);
  const segment = menu.getByRole("combobox", { name: "Logement loué" });
  await segment.click();
  await page.getByRole("option", { name: "Maison" }).click();
  await expect(page).toHaveURL(/segment=house/);
  await expect(segment).toHaveText("Maison");
  await menu.getByRole("button", { name: "Réinitialiser les filtres" }).click();
  await expect(page).toHaveURL(/segment=flat/);
  await expect(segment).toHaveText("Appartement");
  await page.keyboard.press("Escape");
  await expect(menu).toBeHidden();
  await expect(trigger).toBeFocused();
});

test("paginates on the server and follows the browser history", async ({
  page,
}) => {
  await page.route("**/v1/territories?*", async (route) => {
    const url = new URL(route.request().url());
    expect(url.searchParams.get("limit")).toBe("50");
    const second = url.searchParams.get("offset") === "50";
    const name = second ? "Grenoble" : "Annecy";
    const code = second ? "38185" : "74010";
    await route.fulfill({
      json: {
        total: 51,
        limit: 50,
        offset: second ? 50 : 0,
        items: [
          {
            name,
            code,
            level: "commune",
            latitude: 45,
            longitude: 6,
            population: 100000,
            department_code: code.slice(0, 2),
            region_code: "84",
            geography_version: "cog-2025",
          },
        ],
      },
    });
  });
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

  const map = page.getByRole("region", { name: "Carte des territoires" });
  await expect(map).toBeVisible();

  const result = page.getByRole("button", {
    name: "Bourg-en-Bresse",
    exact: true,
  });

  await result.click();

  await expect(result).toHaveAttribute("aria-pressed", "true");
  await expect(
    page.getByRole("region", { name: "Résultats" }).getByRole("listitem"),
  ).toHaveCount(12);
  await expect(page).toHaveURL(/selected=01053/);
  await page.getByRole("button", { name: "Zoom avant" }).click();
  await page.getByRole("button", { name: "Recentrer" }).click();
  await expect(map.locator("canvas")).toBeVisible();

  await page.getByRole("button", { name: "Comparer Bourg-en-Bresse" }).click();
  await page.getByRole("button", { name: "Annecy", exact: true }).click();
  await page.getByRole("button", { name: "Comparer Annecy" }).click();
  await page.getByRole("link", { name: "Comparer 2/4" }).click();

  for (const name of [
    "Indicateurs de ventes comparés",
    "Synthèse par territoire",
  ]) {
    const table = page.getByRole("table", { name });
    const headers = table.getByRole("columnheader");

    await expect(headers).toHaveCount(3);
    await expect(headers.nth(1)).toContainText(/Bourg-en-Bresse.*01053/);
    await expect(headers.nth(2)).toContainText(/Annecy.*74010/);
    await expect(
      table.getByRole("rowheader", { name: "Prix médian au m²" }),
    ).toBeVisible();
  }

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
    page.getByText("Aucun territoire ne correspond à ces filtres."),
  ).toBeVisible();
  await expect(
    page.getByText("Aucun territoire à placer sur la carte."),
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
  await expect(page.getByText("Recherche des territoires…")).toBeVisible();

  failure.resolve();
  await expect(
    page.getByText("La liste des territoires est indisponible."),
  ).toBeVisible();
  await expect(
    page.getByText("Les territoires de la carte sont indisponibles."),
  ).toBeVisible();

  await page.unroute(request);
  await page.getByRole("button", { name: "Réessayer" }).click();
  await expect(
    page.getByRole("button", { name: "Annecy", exact: true }),
  ).toBeVisible();
});

test("links to a profile and preserves the comparison across navigation", async ({
  page,
}) => {
  await page.goto("/?selected=01053");
  await page.getByRole("link", { name: "Voir la fiche" }).click();
  await expect(page).toHaveURL(/territoires\/commune\/01053/);
  await expect(
    page.getByRole("heading", { name: "Bourg-en-Bresse" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Ajouter à la comparaison" }).click();
  await page.getByRole("button", { name: "Retour à la carte" }).click();
  await expect(
    page.getByRole("button", { name: "Retirer Bourg-en-Bresse" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Plus d’options" }).click();
  await page.getByRole("menuitem", { name: "Sources et méthodes" }).click();
  await expect(page.getByRole("dialog")).toContainText("à partir de 5 ventes");
  await page.keyboard.press("Escape");
  await expect(
    page.getByRole("button", { name: "Plus d’options" }),
  ).toBeFocused();
});

test("uses the chosen year for the profile and reuses the chart history", async ({
  page,
}) => {
  let requests = 0;
  await page.route("**/v1/territories/commune/01053/profile*", (route) =>
    route.fulfill({
      json: {
        territory: { code: "01053", level: "commune", name: "Bourg-en-Bresse" },
        themes: [
          {
            theme: "sales",
            label: "Ventes immobilières",
            category: "market",
            year: 2026,
            indicators: [
              {
                code: "median_price_m2",
                label: "Prix médian au m²",
                unit: "€/m²",
              },
            ],
            publication: { years: [2026, 2025, 2024] },
            observations: [],
          },
        ],
      },
    }),
  );
  await page.route("**/v1/themes/sales/indicators?*", (route) => {
    requests += 1;

    return route.fulfill({
      json: {
        items: [
          { year: 2025, values: { median_price_m2: 4200, sales_count: 102 } },
          { year: 2024, values: { median_price_m2: 3800, sales_count: 87 } },
        ],
      },
    });
  });
  await page.goto("/territoires/commune/01053?period=2024");
  const overview = page.getByRole("tabpanel", { name: "Synthèse" });
  await expect(overview).toContainText(/3\s*800 €/);
  await page.getByRole("combobox", { name: "Année" }).click();
  await page.getByRole("option", { name: "2025" }).click();
  await expect(page).toHaveURL(/period=2025/);
  await expect(overview).toContainText(/4\s*200 €/);
  await expect(overview.getByText("102", { exact: true })).toBeVisible();
  expect(requests).toBe(1);
  const history = page.getByRole("tab", { name: "Historique" });
  await history.click();
  await page.getByRole("combobox", { name: "Année" }).click();
  await page.getByRole("option", { name: "2026" }).click();
  await expect(page).toHaveURL(/period=2026/);
  await expect(history).toHaveAttribute("aria-selected", "true");
});

test("explains unsupported profile themes and switches levels on the map", async ({
  page,
}) => {
  await page.route("**/v1/territories/departement/69/profile*", (route) =>
    route.fulfill({
      json: {
        territory: { code: "69", level: "departement", name: "Rhône" },
        themes: [
          {
            theme: "rents",
            category: "market",
            label: "Loyers",
            status: "missing",
            observations: [],
            publication: { years: [] },
          },
        ],
      },
    }),
  );
  await page.goto("/territoires/departement/69?theme=rents");
  await expect(
    page.getByText("Ce thème est indisponible pour ce territoire."),
  ).toBeVisible();
  await page.getByRole("combobox", { name: "Niveau géographique" }).click();
  await page.getByRole("option", { name: "Communes" }).click();
  await expect(page).toHaveURL(/\/\?.*level=commune/);
  await expect(
    page.getByRole("region", { name: "Carte des territoires" }),
  ).toBeVisible();
});

test("keeps the selection while searching profiles and filtering the comparison", async ({
  page,
}) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.route("https://geo.api.gouv.fr/**", (route) =>
    route.fulfill({ json: [] }),
  );
  await page.goto("/territoires/commune/01053");
  const bar = page.getByRole("complementary", { name: "Sélection à comparer" });
  await expect(bar).toHaveCount(0);
  await page.getByRole("button", { name: "Ajouter à la comparaison" }).click();
  await expect(bar).toContainText("Bourg-en-Bresse");

  const search = page.getByRole("combobox", {
    name: "Rechercher un territoire",
  });

  await search.fill("Annecy");
  await page
    .getByRole("option", { name: /^Annecy/ })
    .first()
    .click();
  await expect(page.getByRole("heading", { name: "Annecy" })).toBeVisible();
  await expect(search).toHaveValue("");
  await page.getByRole("button", { name: "Ajouter à la comparaison" }).click();
  await bar.getByRole("link", { name: "Comparer 2/4" }).click();
  await expect(search).toBeVisible();
  await page.getByRole("button", { name: "Filtres" }).click();
  const filters = page.getByRole("dialog", { name: "Filtres" });
  await expect(
    filters.getByRole("combobox", { name: "Département" }),
  ).toHaveCount(0);
  await filters.getByRole("combobox", { name: "Type de bien" }).click();
  await page.getByRole("option", { name: "Maison" }).click();
  await expect(page).toHaveURL(/property=Maison/);
  await page.keyboard.press("Escape");
  await expect(page.getByRole("button", { name: "Filtres" })).toContainText(
    "Maison",
  );
  await expect(
    page.getByRole("button", { name: "Retirer Annecy" }),
  ).toBeVisible();
});

test("changes theme, clears incompatible selections and loads departments in one request", async ({
  page,
}) => {
  await page.goto("/?compare=%5B%2201053%22%5D");
  await page.getByRole("button", { name: /Changer de thème/ }).click();
  await page.getByRole("option", { name: /^Loyers/ }).click();
  await expect(page).toHaveURL(/theme=rents/);
  await page.getByRole("combobox", { name: "Niveau géographique" }).click();

  const request = page.waitForRequest(
    (req) =>
      req.url().includes("/v1/territories?") &&
      req.url().includes("level=departement"),
  );

  await page.getByRole("option", { name: "Départements" }).click();
  expect(new URL((await request).url()).searchParams.get("limit")).toBe("120");
  await expect(page).toHaveURL(/theme=sales/);
  await expect(
    page.getByRole("complementary", { name: "Sélection à comparer" }),
  ).toHaveCount(0);
  await expect(page).toHaveURL(/compare=%5B%5D/);
  await page.getByRole("button", { name: /Changer de thème/ }).click();
  await expect(page.getByRole("option", { name: /^Loyers/ })).toBeDisabled();
});

test("restores invalid periods without dropping the selected territories", async ({
  page,
}) => {
  await page.goto(
    "/?view=compare&compare=%5B%2201053%22%2C%2274010%22%5D&period=1930",
  );
  await expect(
    page.getByText("Aucune donnée publiée pour cette année."),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Afficher la dernière publication" })
    .click();
  await expect(
    page.getByRole("table", { name: "Indicateurs de ventes comparés" }),
  ).toContainText("Données absentes");
  await page.getByRole("button", { name: /Changer de thème/ }).click();
  await page
    .getByPlaceholder("Rechercher un thème, un indicateur…")
    .fill("BPE");
  await page
    .getByRole("option", { name: /^Équipements/ })
    .first()
    .click();
  await expect(page).toHaveURL(/theme=facilities/);
  await expect(
    page.getByRole("table", { name: "Indicateurs comparés" }),
  ).toBeVisible();
});

test("batches all 101 departments once per year and retains the latest values", async ({
  page,
}) => {
  const publication = {
    id: "1",
    years: [2025, 2024],
    geography_version: "cog-2025",
    datasets: [],
    published_at: "2026-01-01T00:00:00Z",
  };

  const departments = Array.from({ length: 101 }, (_, index) => {
    const code = String(index + 1).padStart(2, "0");

    return {
      code,
      name: "Département " + code,
      level: "departement",
      population: 300000 - index,
      department_code: code,
      region_code: "84",
      geography_version: "cog-2025",
      latitude: 45,
      longitude: 5,
    };
  });

  const requests: string[] = [];
  await page.route("**/v1/themes", (route) =>
    route.fulfill({
      json: {
        items: [
          {
            theme: "sales",
            label: "Ventes",
            category: "market",
            levels: ["departement"],
            publication,
            indicators: [],
            method: "DVF",
            limits: "",
            dimensions: ["dwelling_type", "sale_type"],
          },
        ],
      },
    }),
  );
  await page.route("**/v1/territories?*", (route) => {
    requests.push("departments");

    return route.fulfill({
      json: { items: departments, total: 101, limit: 120, offset: 0 },
    });
  });
  await page.route("**/v1/themes/sales/indicators?*", (route) => {
    const params = new URL(route.request().url()).searchParams;
    const year = Number(params.get("year"));
    requests.push(String(year));
    expect(params.get("limit")).toBe("120");
    expect(params.get("level")).toBe("departement");
    expect(params.has("codes")).toBe(false);

    return route.fulfill({
      json: {
        items: departments.map(({ code }) => ({
          code,
          year,
          level: "departement",
          values: {
            median_price_m2: year === 2025 ? 3350 : 2400,
            q25_price_m2: 1700,
            sales_count: 120,
          },
        })),
        total: 101,
        limit: 120,
        offset: 0,
        publication,
      },
    });
  });
  await page.goto("/?level=departement");
  await expect(
    page.getByRole("button", { name: "Département 101" }),
  ).toContainText(/3\s*350/);
  await expect(page.locator('[data-slot="chart"]').first()).toBeVisible();
  expect(requests.toSorted()).toEqual(["2024", "2025", "departments"]);
});

test("copies the current URL in the click gesture without the Clipboard API", async ({
  page,
}) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "clipboard", { value: undefined });
  });
  await page.goto("/?department=69&theme=sales");
  await page.getByRole("button", { name: "Plus d’options" }).click();
  await page.getByRole("menuitem", { name: "Partager et exporter" }).click();
  await page.getByRole("menuitem", { name: "Copier le lien" }).click();
  await expect(
    page.getByRole("menuitem", { name: "Lien copié" }),
  ).toBeVisible();
  await expect(
    page.getByRole("textbox", { name: "Lien de la sélection" }),
  ).toHaveCount(0);
  await page.keyboard.press("Escape");
  await page.keyboard.press("Escape");
  await page.evaluate(() => {
    document.body.appendChild(document.createElement("textarea")).focus();
  });
  await page.keyboard.press("ControlOrMeta+v");
  await expect(page.locator("textarea:focus")).toHaveValue(page.url());
});

test("copies a profile using the Clipboard API and exposes its sources", async ({
  page,
}) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "clipboard", {
      value: {
        writeText: (text: string) => {
          sessionStorage.setItem("copied", text);

          return Promise.resolve();
        },
      },
    });
  });
  await page.goto("/territoires/commune/01053?property=Maison");
  await page.getByRole("button", { name: "Plus d’options" }).click();
  await page.getByRole("menuitem", { name: "Copier le lien" }).click();
  await expect(
    page.getByRole("menuitem", { name: "Lien copié" }),
  ).toBeVisible();
  expect(await page.evaluate(() => sessionStorage.getItem("copied"))).toBe(
    page.url(),
  );
  await page.getByRole("menuitem", { name: "Sources et méthodes" }).click();
  await expect(page.getByRole("dialog")).toContainText("à partir de 5 ventes");
});

test("offers manual sharing only when copying is blocked", async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "clipboard", { value: undefined });
    Object.defineProperty(document, "execCommand", { value: () => false });
  });
  await page.goto("/?department=69&theme=sales");
  await page.getByRole("button", { name: "Plus d’options" }).click();
  await page.getByRole("menuitem", { name: "Partager et exporter" }).click();
  await page.getByRole("menuitem", { name: "Copier le lien" }).click();
  const url = page.getByRole("textbox", { name: "Lien de la sélection" });
  await expect(url).toHaveValue(page.url());
  await expect(url).toBeFocused();
  await expect(url).toHaveValue(/department=%2269%22/);
});

test("finds a theme without accents and opens it from the keyboard on mobile", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.getByRole("button", { name: /Changer de thème/ }).click();
  const search = page.getByRole("combobox", { name: "Rechercher un thème" });
  await search.fill("ecoles primaires");
  await expect(
    page.getByRole("option", { name: /^Écoles primaires/ }),
  ).toBeVisible();
  await search.press("Enter");
  await expect(page).toHaveURL(/theme=primary_schools/);
  await expect(search).toHaveCount(0);
});

test("fades only the scrollable edges of the profile theme menu", async ({
  page,
}) => {
  await page.goto("/territoires/commune/01053");
  await expect(
    page.getByRole("heading", { name: "Autres repères" }),
  ).toBeVisible();
  await page.getByRole("button", { name: /Changer de thème/ }).click();
  const list = page.getByRole("listbox");

  const edges = () =>
    list.evaluate((element) => {
      const style = getComputedStyle(element);

      return [
        style.getPropertyValue("--fade-top"),
        style.getPropertyValue("--fade-bottom"),
      ].map((value) => Number.parseFloat(value) > 0);
    });

  await expect(list).not.toHaveCSS("mask-image", "none");
  await expect.poll(edges).toEqual([false, true]);
  await list.evaluate((element) => {
    element.scrollTop = (element.scrollHeight - element.clientHeight) / 2;
  });
  await expect.poll(edges).toEqual([true, true]);
  await list.evaluate((element) => {
    element.scrollTop = element.scrollHeight;
  });
  await expect.poll(edges).toEqual([true, false]);
  const input = page.getByRole("combobox", { name: "Rechercher un thème" });
  await input.fill("fibre");
  await expect.poll(edges).toEqual([false, false]);
  await input.press("Enter");
  await expect(page).toHaveURL(/theme=fibre/);
  await expect(
    page.getByRole("heading", { name: /Couverture fibre/ }),
  ).toBeVisible();
});

test("highlights profile shortcuts without shifting their content", async ({
  page,
}) => {
  await page.goto("/territoires/commune/01053");

  const shortcut = page
    .getByRole("complementary")
    .getByRole("button", { name: /Couverture fibre/ });

  const highlight = () =>
    shortcut.evaluate(
      (element) => getComputedStyle(element, "::before").opacity,
    );

  await expect(shortcut).toBeVisible();
  const label = shortcut.getByText("Couverture fibre");
  const bounds = await label.boundingBox();
  await shortcut.hover();
  await expect.poll(highlight).toBe("1");
  expect(await label.boundingBox()).toEqual(bounds);

  await page.mouse.move(0, 0);
  await expect.poll(highlight).toBe("0");
  await page.emulateMedia({ reducedMotion: "reduce" });
  await shortcut.hover();
  expect(await highlight()).toBe("1");
  await expect(shortcut).toHaveCSS("transition-duration", "0s");

  await page.mouse.move(0, 0);
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await shortcut.focus();
  await page.keyboard.press("Tab");
  await page.keyboard.press("Shift+Tab");
  await expect(shortcut).toBeFocused();
  expect(await highlight()).toBe("1");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/theme=fibre/);
});

test.describe("touch input", () => {
  test.use({ hasTouch: true, viewport: { width: 390, height: 844 } });

  test("does not leave a hover highlight on a profile shortcut", async ({
    page,
  }) => {
    await page.goto("/territoires/commune/01053");

    const shortcut = page
      .getByRole("complementary")
      .getByRole("button", { name: /Couverture fibre/ });

    await page.emulateMedia({ reducedMotion: "reduce" });
    await shortcut.hover();
    expect(
      await shortcut.evaluate(
        (element) => getComputedStyle(element, "::before").opacity,
      ),
    ).toBe("0");
    await shortcut.tap();
    await expect(page).toHaveURL(/theme=fibre/);
  });
});

test("draws comparison bars in the right orientation from the first render", async ({
  page,
}) => {
  await page.route("**/v1/themes/sales/comparison?*", (route) =>
    route.fulfill({
      json: {
        theme: "sales",
        year: 2025,
        publication: { years: [2025, 2024] },
        indicators: [
          { code: "median_price_m2", label: "Prix médian au m²", unit: "€/m²" },
        ],
        items: [
          {
            territory: { code: "69123", name: "Lyon" },
            status: "available",
            observation: { values: { median_price_m2: 4200 } },
          },
          {
            territory: { code: "74010", name: "Annecy" },
            status: "available",
            observation: { values: { median_price_m2: 5300 } },
          },
        ],
      },
    }),
  );
  await page.goto("/?view=compare&compare=%5B%2269123%22%2C%2274010%22%5D");

  for (const [width, axis] of [
    [1280, "bottom"],
    [390, "left"],
  ] as const) {
    await page.setViewportSize({ width, height: 844 });
    await page.getByRole("tab", { name: "Historique" }).click();

    const trace = await page.evaluateHandle(() => {
      const axes = new Set<string>();

      const observer = new MutationObserver(() => {
        for (const tick of document.querySelectorAll(
          '[data-slot="chart"] text[orientation]',
        )) {
          if (tick.textContent === "Lyon")
            axes.add(tick.getAttribute("orientation") ?? "");
        }
      });

      observer.observe(document.body, {
        subtree: true,
        childList: true,
        attributes: true,
      });

      return { axes, observer };
    });

    await page.getByRole("tab", { name: "Comparaison" }).click();
    await expect(
      page
        .locator(`[data-slot="chart"] text[orientation="${axis}"]`)
        .filter({ hasText: "Lyon" }),
    ).toBeVisible();
    expect(
      await trace.evaluate(({ axes, observer }) => {
        observer.disconnect();

        return [...axes];
      }),
    ).toEqual([axis]);
    await trace.dispose();
  }
});

test("sorts raw territory values, filters labels and restores the original order", async ({
  page,
}) => {
  await page.route("**/v1/themes/sales/comparison?*", (route) =>
    route.fulfill({
      json: {
        theme: "sales",
        year: 2025,
        indicators: [
          { code: "median_price", label: "Prix médian", unit: "€" },
          { code: "median_price_m2", label: "Prix médian au m²", unit: "€/m²" },
          { code: "sales_count", label: "Nombre de ventes", unit: "ventes" },
          { code: "median_surface", label: "Surface médiane", unit: "m²" },
        ],
        items: [
          {
            territory: { code: "01053", name: "Bourg-en-Bresse" },
            status: "available",
            observation: {
              values: {
                median_price: 110000,
                median_price_m2: 9000,
                sales_count: 0,
                median_surface: null,
              },
            },
          },
          {
            territory: { code: "74010", name: "Annecy" },
            status: "missing",
            observation: null,
          },
        ],
      },
    }),
  );
  await page.goto("/?view=compare&compare=%5B%2201053%22%2C%2274010%22%5D");

  const table = page.getByRole("table", {
    name: "Indicateurs de ventes comparés",
  });

  const column = table.getByRole("columnheader", { name: /Bourg-en-Bresse/ });
  const button = column.getByRole("button");
  const rows = table.getByRole("rowheader");

  const input = page.getByRole("searchbox", {
    name: "Filtrer les indicateurs",
  });

  await button.click();
  await expect(column).toHaveAttribute("aria-sort", "ascending");
  await expect(rows).toHaveText([
    "Nombre de ventes",
    "Prix médian au m²",
    "Prix médian",
    "Surface médiane",
  ]);
  await button.press("Enter");
  await expect(column).toHaveAttribute("aria-sort", "descending");
  await expect(rows).toHaveText([
    "Prix médian",
    "Prix médian au m²",
    "Nombre de ventes",
    "Surface médiane",
  ]);
  await button.click();
  await expect(column).not.toHaveAttribute("aria-sort");
  await button.click();
  await input.fill("prix MEDIAN");
  await expect(rows).toHaveText(["Prix médian au m²", "Prix médian"]);
  await input.fill("introuvable");
  await expect(table).toContainText("Aucun résultat pour ce filtre.");
  await expect(
    page
      .getByRole("table", { name: "Synthèse par territoire" })
      .getByRole("rowheader"),
  ).toHaveCount(7);
  await page
    .getByRole("button", { name: "Réinitialiser le tri et le filtre" })
    .click();
  await expect(input).toBeFocused();
  await expect(input).toHaveValue("");
  await expect(rows).toHaveText([
    "Prix médian",
    "Prix médian au m²",
    "Nombre de ventes",
    "Surface médiane",
  ]);
});

test("keeps four territories readable on narrow screens and preserves removals on the map", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 740 });
  const codes = ["01053", "43157", "63113", "69123"];
  await page.goto(
    "/?view=compare&compare=" + encodeURIComponent(JSON.stringify(codes)),
  );

  const summary = page.getByRole("table", { name: "Synthèse par territoire" });
  await expect(summary.getByRole("columnheader")).toHaveCount(5);
  await expect(
    page.getByRole("button", { name: "Retirer Clermont-Ferrand" }),
  ).toBeVisible();

  for (const width of [320, 390, 768, 1366]) {
    await page.setViewportSize({ width, height: 800 });

    await expect
      .poll(() =>
        page.evaluate(
          () =>
            document.documentElement.scrollWidth <=
            document.documentElement.clientWidth,
        ),
      )
      .toBe(true);
  }

  await page.setViewportSize({ width: 390, height: 800 });
  const first = summary.getByRole("rowheader").first();
  const header = summary.getByRole("columnheader").first();
  await summary.scrollIntoViewIfNeeded();
  const start = await first.boundingBox();

  await summary.evaluate((element) => {
    const viewport = element.parentElement;

    if (viewport) viewport.scrollLeft = viewport.scrollWidth;
  });
  await expect
    .poll(() =>
      summary.evaluate((element) => element.parentElement?.scrollLeft),
    )
    .toBeGreaterThan(0);
  expect((await first.boundingBox())?.x).toBe(start?.x);
  expect((await header.boundingBox())?.x).toBe(start?.x);

  await page.getByRole("button", { name: "Retirer Clermont-Ferrand" }).click();
  await expect(summary.getByRole("columnheader")).toHaveCount(4);
  await page.getByRole("button", { name: "Retour à la carte" }).click();
  await expect(page.getByRole("link", { name: "Comparer 3/4" })).toBeVisible();
  await page.getByRole("link", { name: "Comparer 3/4" }).click();
  await expect(
    page.getByRole("button", { name: "Retirer Clermont-Ferrand" }),
  ).toHaveCount(0);
  await expect(
    page.getByRole("button", { name: "Retirer Le Puy-en-Velay" }),
  ).toBeVisible();
});

test("keeps the share submenu open across a diagonal and supports arrow keys", async ({
  page,
}) => {
  await page.clock.install();
  await page.goto("/");
  const trigger = page.getByRole("button", { name: "Plus d’options" });
  await trigger.click();
  const share = page.getByRole("menuitem", { name: "Partager et exporter" });
  await share.hover();
  const submenu = page.getByRole("menu", { name: "Partager et exporter" });
  await expect(submenu).toBeVisible();
  await page.clock.pauseAt(
    new Date((await page.evaluate(() => Date.now())) + 1000),
  );
  const bounds = await submenu.boundingBox();

  if (!bounds) throw new Error("Missing share menu bounds");
  await page.mouse.move(
    bounds.x + bounds.width - 24,
    bounds.y + bounds.height - 18,
    { steps: 10 },
  );
  await page.clock.resume();
  await expect(submenu).toBeVisible();
  await page.getByRole("menuitem", { name: "Copier le lien" }).hover();
  await page.keyboard.press("ArrowLeft");
  await expect(share).toBeFocused();
  await page.keyboard.press("ArrowRight");
  await expect(
    page.getByRole("menuitem", { name: "Copier le lien" }),
  ).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(trigger).toBeFocused();
});

test("chooses a suggestion without reducing the list to a single territory", async ({
  page,
}) => {
  await page.route("https://geo.api.gouv.fr/**", (route) =>
    route.fulfill({ json: [] }),
  );
  await page.goto("/");

  const input = page.getByRole("combobox", {
    name: "Rechercher un territoire",
  });

  await input.fill("Annecy");
  await page
    .getByRole("option", { name: /^Annecy/ })
    .first()
    .click();
  await expect(
    page.getByRole("button", { name: "Annecy", exact: true }),
  ).toHaveAttribute("aria-expanded", "true");
  await expect(
    page.getByRole("button", { name: "Bourg-en-Bresse", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("region", { name: "Résultats" }).getByRole("listitem"),
  ).toHaveCount(12);
  await expect(input).toHaveValue("");
});

test("exposes share actions directly on phones without obscuring the list", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto("/?selected=01053");
  const trigger = page.getByRole("button", { name: "Plus d’options" });
  await trigger.click();
  await expect(
    page.getByRole("menuitem", { name: "Copier le lien" }),
  ).toBeInViewport({ ratio: 1 });
  await expect(
    page.getByRole("menuitem", { name: "Exporter en CSV" }),
  ).toBeDisabled();
  await expect(
    page.getByRole("menuitem", { name: "Partager et exporter" }),
  ).toHaveCount(0);
  await page.keyboard.press("Escape");
  await expect(trigger).toBeFocused();
  await expect(
    page.getByRole("button", { name: "Bourg-en-Bresse", exact: true }),
  ).toHaveAttribute("aria-expanded", "true");
  await expect(
    page.getByRole("region", { name: "Résultats" }).getByRole("listitem"),
  ).toHaveCount(12);
});

test("labels zero and missing values and restores historical indicators from a shared URL", async ({
  page,
}) => {
  const indicators = [
    { code: "median_price_m2", label: "Prix médian au m²", unit: "€/m²" },
    { code: "sales_count", label: "Nombre de ventes", unit: "ventes" },
  ];

  const publication = { years: [2025, 2024] };

  const territories = [
    { code: "69123", name: "Lyon" },
    { code: "74010", name: "Annecy" },
  ];

  await page.route("**/v1/themes/sales/comparison?*", (route) =>
    route.fulfill({
      json: {
        theme: "sales",
        year: 2025,
        publication,
        indicators,
        items: territories.map((territory, index) => ({
          territory,
          status: index ? "missing" : "available",
          observation: index
            ? null
            : { year: 2025, values: { sales_count: 0, median_price_m2: null } },
        })),
      },
    }),
  );
  await page.route("**/v1/themes/sales/indicators?*", (route) =>
    route.fulfill({
      json: {
        items: territories.map(({ code }) => ({
          code,
          year: 2024,
          values: { median_price_m2: 2400, sales_count: 120 },
        })),
      },
    }),
  );
  await page.goto("/?view=compare&compare=%5B%2269123%22%2C%2274010%22%5D");
  const chart = page.locator('[data-slot="chart"]').first();

  for (const width of [1280, 390]) {
    await page.setViewportSize({ width, height: 844 });
    await expect(chart.getByText("0 ventes", { exact: true })).toBeVisible();
    await expect(chart.getByText("n.d.", { exact: true })).toBeVisible();
  }

  await page.getByRole("tab", { name: "Historique" }).click();

  const indicator = page.getByRole("combobox", {
    name: "Indicateur du graphique",
  });

  await expect(indicator).toHaveText("Prix médian au m²");
  await indicator.click();
  await page.getByRole("option", { name: "Nombre de ventes" }).click();
  await expect(page).toHaveURL(/indicator=sales_count/);
  await page.reload();
  await expect(page.getByRole("tab", { name: "Historique" })).toHaveAttribute(
    "aria-selected",
    "true",
  );
  await expect(indicator).toHaveText("Nombre de ventes");
  await expect(
    page.getByRole("table", { name: "Historique par année" }),
  ).toContainText("120 ventes");

  await indicator.click();
  await page.getByRole("option", { name: "Prix médian au m²" }).click();
  await page.getByRole("tab", { name: "Comparaison" }).click();

  for (const width of [390, 1280]) {
    await page.setViewportSize({ width, height: 844 });
    await expect(chart.getByText("n.d.", { exact: true })).toHaveCount(2);
  }
});
