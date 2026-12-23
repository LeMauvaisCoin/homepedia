import { expect, test } from "bun:test";
import type { ThemeObservation, ThemeSummary } from "@homepedia/api-client";
import { renderToStaticMarkup } from "react-dom/server";
import { ThemeCharts } from "./theme-charts";

function renderChart(
  theme: ThemeSummary["theme"],
  values: ThemeObservation["values"],
) {
  const observation = {
    code: "01053",
    level: "commune",
    year: 2025,
    values,
  } satisfies ThemeObservation;

  return renderToStaticMarkup(
    <ThemeCharts theme={theme} observation={observation} />,
  );
}

test("draws distributions with zero categories but never invents missing portions", () => {
  const dwellings = {
    main_residences: 35,
    secondary_residences: 0,
    vacant_dwellings: 5,
    dwellings: 40,
  };

  expect(renderChart("housing", dwellings)).toContain(
    "Occupation des logements",
  );
  expect(
    renderChart("housing", { ...dwellings, secondary_residences: null }),
  ).toBe("");
  expect(
    renderChart("housing", {
      main_residences: 0,
      secondary_residences: 0,
      vacant_dwellings: 0,
      dwellings: 0,
    }),
  ).toBe("");
});

test("displays hazards reported as present, absent or unknown independently", () => {
  const markup = renderChart("risks", {
    flood_risk: true,
    ground_movement_risk: false,
    earthquake_risk: null,
  });

  expect(markup).toContain("Inondation");
  expect(markup).toContain("Oui");
  expect(markup).toContain("Non<");
  expect(markup).toContain("Non disponible");
});

test("does not render a chart when the theme or territory has no distribution", () => {
  expect(renderChart("sales", { sales_count: 5 })).toBe("");
  expect(
    renderToStaticMarkup(<ThemeCharts theme="energy" observation={null} />),
  ).toBe("");
});
