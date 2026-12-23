import type {
  TerritoryProfile,
  TerritoryThemeEntry,
} from "@homepedia/api-client";
import { HouseIcon } from "@phosphor-icons/react/House";
import { KeyIcon } from "@phosphor-icons/react/Key";
import { LightningIcon } from "@phosphor-icons/react/Lightning";
import { ShieldWarningIcon } from "@phosphor-icons/react/ShieldWarning";
import { StorefrontIcon } from "@phosphor-icons/react/Storefront";
import { WalletIcon } from "@phosphor-icons/react/Wallet";
import { WifiHighIcon } from "@phosphor-icons/react/WifiHigh";
import { Badge } from "@/components/ui/badge";
import { dimensions } from "./api";
import {
  formatDimensions,
  formatIndicator,
  formatMetric,
  isLowCount,
  ratios,
} from "./metrics";
import type { ExplorerSearch } from "./search";

export const highlights = [
  { theme: "sales", label: "Prix médian au m²", icon: HouseIcon },
  { theme: "rents", label: "Loyer mensuel CC", icon: KeyIcon },
  { theme: "income", label: "Niveau de vie médian", icon: WalletIcon },
  { theme: "energy", label: "DPE classés F ou G", icon: LightningIcon },
  { theme: "fibre", label: "Couverture fibre", icon: WifiHighIcon },
  { theme: "risks", label: "Catastrophes naturelles", icon: ShieldWarningIcon },
] as const;

export const comparisonHighlights = [
  ...highlights,
  { theme: "facilities", label: "Équipements", icon: StorefrontIcon },
] as const;

export function observationFor(
  entry: TerritoryThemeEntry,
  search: ExplorerSearch,
) {
  const filters = dimensions({ ...search, theme: entry.theme });

  return entry.observations.find((observation) =>
    Object.entries(filters).every(
      ([key, value]) =>
        value == null || observation.dimensions?.[key] === value,
    ),
  );
}

export function HighlightValue({
  profile,
  theme,
  search,
}: {
  profile: TerritoryProfile;
  theme: (typeof comparisonHighlights)[number]["theme"];
  search: ExplorerSearch;
}) {
  const entry = profile.themes.find((item) => item.theme === theme);
  const observation = entry && observationFor(entry, search);
  const slice = formatDimensions(dimensions({ ...search, theme }));

  const clay =
    theme === "risks"
      ? profile.themes.find((item) => item.theme === "clay_risk")
          ?.observations[0]
      : undefined;

  const clayRisk =
    clay &&
    [
      "Aléa argile",
      formatIndicator(
        { code: "exposure_class", unit: "" },
        clay.values.exposure_class,
      ),
      clay.year,
    ].join(" · ");

  if (!observation) {
    return (
      <div className="text-sm text-muted-foreground max-sm:w-32 max-sm:whitespace-normal">
        {entry?.status === "unpublished" ? "Non publié" : "Données absentes"}
        <div className="text-xs">
          {[entry?.year, slice, clayRisk].filter(Boolean).join(" · ")}
        </div>
      </div>
    );
  }

  const values = observation.values;

  const amount =
    theme === "energy" || theme === "fibre"
      ? ratios(theme, observation)[0]?.value
      : formatMetric(theme, observation);

  let detail;

  if (theme === "sales") {
    detail = formatIndicator(
      {
        code: "sales_count",
        unit: "ventes",
      },
      values.sales_count,
    );
  } else if (theme === "income") {
    detail =
      "Pauvreté · " +
      formatIndicator({ code: "poverty_rate", unit: "%" }, values.poverty_rate);
  } else if (theme === "rents") {
    detail =
      "Estimation · " +
      formatIndicator({ code: "estimated_on", unit: "" }, values.estimated_on);
  } else if (theme === "energy" && isLowCount(theme, observation)) {
    detail = formatIndicator(
      { code: "diagnoses", unit: "diagnostics" },
      values.diagnoses,
    );
  } else if (theme === "fibre" || theme === "energy") {
    detail = formatMetric(theme, observation);
  } else if (theme === "risks") {
    detail = clayRisk;
  }

  return (
    <div className="grid gap-1 tabular-nums max-sm:w-32 max-sm:whitespace-normal">
      <span className="font-semibold tracking-tight">{amount}</span>
      <span className="text-xs text-muted-foreground">
        {[observation.year, slice].filter(Boolean).join(" · ")}
      </span>
      {detail && (
        <span className="text-xs text-muted-foreground">{detail}</span>
      )}
      {isLowCount(theme, observation) && (
        <Badge variant="outline">Faible effectif</Badge>
      )}
    </div>
  );
}
