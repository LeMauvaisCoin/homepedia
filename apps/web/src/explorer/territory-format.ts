import { countFormat } from "./format";
import type { Territory, ThemeObservation } from "@homepedia/api-client";
import { formatMetric, metricValue, primaryIndicator } from "./metrics";
import type { ExplorerSearch } from "./search";

const compactFormat = new Intl.NumberFormat("fr-FR", {
  notation: "compact",
  maximumFractionDigits: 1,
});

const euroThemes = new Set<ExplorerSearch["theme"]>(["sales", "income"]);

export function placeName({
  name,
  department_code,
}: Pick<Territory, "name" | "department_code">) {
  return department_code ? `${name} (${department_code})` : name;
}

export function compactPopulation(population: number | null) {
  return population == null
    ? undefined
    : compactFormat.format(population) + " hab.";
}

export function roundedMetric(
  theme: ExplorerSearch["theme"],
  observation: ThemeObservation | undefined,
) {
  const value = metricValue(theme, observation);

  if (!observation || value == null || !euroThemes.has(theme))
    return formatMetric(theme, observation);

  return formatMetric(theme, {
    ...observation,
    values: {
      ...observation.values,
      [primaryIndicator(theme)]: Math.round(value),
    },
  });
}

export function comparisonName(
  territory: Pick<Territory, "code" | "name">,
  territories: Pick<Territory, "code" | "name">[],
) {
  const { code, name } = territory;

  return territories.some((item) => item.name === name && item.code !== code)
    ? name + " (" + code + ")"
    : name;
}

export function markerText(
  theme: ExplorerSearch["theme"],
  observation: ThemeObservation | undefined,
) {
  const value = observation?.values[primaryIndicator(theme)];

  if (value == null) return "N.D.";

  return (
    theme === "sales" && typeof value === "number"
      ? `${countFormat.format(Math.round(value))} €`
      : roundedMetric(theme, observation)
  ).replace(/\s/gu, " ");
}
