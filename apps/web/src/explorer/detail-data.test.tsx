import { expect, test } from "bun:test";
import type {
  TerritoryProfile,
  TerritoryThemeEntry,
  ThemeObservation,
} from "@homepedia/api-client";
import { renderToStaticMarkup } from "react-dom/server";
import { historyRows } from "./detail-data";
import { HighlightValue, observationFor } from "./detail-summary";
import { explorerSearchSchema } from "./search";

const search = explorerSearchSchema.parse({ period: 2022 });

const territory = {
  code: "01053",
  name: "Bourg-en-Bresse",
  level: "commune",
  department_code: "01",
  region_code: "84",
  longitude: 5.24,
  latitude: 46.2,
  population: 42372,
  geography_version: "cog-2025",
} satisfies TerritoryProfile["territory"];

const sale: ThemeObservation = {
  code: territory.code,
  level: territory.level,
  year: 2025,
  dimensions: { dwelling_type: "Appartement", sale_type: "Vente" },
  values: { median_price_m2: 2400, sales_count: 8, q25_price_m2: null },
};

const entry: TerritoryThemeEntry = {
  theme: "sales",
  category: "market",
  year: sale.year,
  publication: {
    years: [2025, 2024],
    id: "sales",
    geography_version: territory.geography_version,
    datasets: [],
    published_at: "2026-03-01T00:00:00Z",
  },
  method: "",
  limits: "",
  indicators: [],
  label: "Ventes immobilières",
  status: "available",
  observations: [sale],
};

test("match both dimensions of the sale, even outside the selected year and theme", () => {
  const existing = {
    ...sale,
    dimensions: { dwelling_type: "Maison", sale_type: "Vente" },
  };

  const newBuild = {
    ...sale,
    dimensions: { dwelling_type: "Maison", sale_type: "VEFA" },
  };

  const sales = { ...entry, observations: [sale, existing, newBuild] };

  const selected = {
    ...search,
    theme: "fibre",
    property: "Maison",
    sale: "VEFA",
  } as const;

  expect(observationFor(sales, selected)).toBe(newBuild);
  expect(observationFor(sales, { ...search, sale: "VEFA" })).toBeUndefined();
});

test("show the actual year and a warning when few sales hide quartiles", () => {
  const profile = { territory, year: null, themes: [entry] };

  const html = renderToStaticMarkup(
    <HighlightValue profile={profile} theme="sales" search={search} />,
  );

  expect(html).toContain("2025");
  expect(html).toContain("8 ventes");
  expect(html).toContain("Faible effectif");
});

test("distinguish an unpublished theme from a missing slice and a zero value", () => {
  const profile = { territory, year: null, themes: [entry] };

  const missing = renderToStaticMarkup(
    <HighlightValue
      profile={profile}
      theme="sales"
      search={{ ...search, property: "Maison" }}
    />,
  );

  expect(missing).toContain("Données absentes");

  const unpublished: TerritoryThemeEntry = {
    ...entry,
    publication: null,
    year: null,
    status: "unpublished",
    observations: [],
  };

  const inactive = renderToStaticMarkup(
    <HighlightValue
      profile={{ ...profile, themes: [unpublished] }}
      theme="sales"
      search={search}
    />,
  );

  expect(inactive).toContain("Non publié");

  const facilities: TerritoryThemeEntry = {
    ...entry,
    theme: "facilities",
    observations: [{ ...sale, dimensions: {}, values: { facilities: 0 } }],
  };

  const zero = renderToStaticMarkup(
    <HighlightValue
      profile={{ ...profile, themes: [facilities] }}
      theme="facilities"
      search={search}
    />,
  );

  expect(zero).toContain("0 équipements");
});

test("align chart and table by code and year with nulls for missing values", () => {
  const second = {
    ...sale,
    code: "69123",
    year: 2023,
    values: { median_price_m2: 3650 },
  };

  const series = [
    { key: "first", code: sale.code },
    { key: "second", code: second.code },
  ];

  const rows = historyRows("sales", series, [2025, 2024, 2023], [second, sale]);

  const expected = [
    {
      year: "2023",
      first: null,
      second: 3650,
      observations: [undefined, second],
    },
    {
      year: "2024",
      first: null,
      second: null,
      observations: [undefined, undefined],
    },
    {
      year: "2025",
      first: 2400,
      second: null,
      observations: [sale, undefined],
    },
  ];

  expect(rows).toEqual(expected);
});

test("plot the selected indicator without replacing missing years or zero counts", () => {
  const values = historyRows(
    "sales",
    [{ code: sale.code, key: "city" }],
    [2025, 2024, 2023],
    [sale, { ...sale, year: 2023, values: { sales_count: 0 } }],
    "sales_count",
  );

  expect(values).toMatchObject([{ city: 0 }, { city: null }, { city: 8 }]);
});
