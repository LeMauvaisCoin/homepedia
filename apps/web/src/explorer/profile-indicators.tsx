import type {
  Territory,
  TerritoryThemeEntry,
  ThemeObservation,
} from "@homepedia/api-client";
import { ChartLineIcon } from "@phosphor-icons/react/ChartLine";
import { ListBulletsIcon } from "@phosphor-icons/react/ListBullets";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { Empty, EmptyHeader, EmptyTitle } from "@/components/ui/empty";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { dimensions } from "./api";
import { History, IndicatorTable } from "./detail-data";
import { observationFor } from "./detail-summary";
import { countFormat } from "./format";
import {
  formatDimensions,
  formatIndicator,
  formatMetric,
  isLowCount,
  metricLabel,
} from "./metrics";
import { ProfileTimeline } from "./profile-timeline";
import type { ExplorerSearch } from "./search";
import { Sources } from "./sources";
import { ThemeCharts } from "./theme-charts";
import { shortName } from "./theme-picker";

function sliceChoices(search: ExplorerSearch) {
  const properties = ["Appartement", "Maison"] as const;
  const sales = ["Vente", "VEFA"] as const;

  const segments = [
    "flat",
    "flat_1_2_rooms",
    "flat_3_rooms_plus",
    "house",
  ] as const;

  switch (search.theme) {
    case "sales":
      return properties.flatMap((property) =>
        sales.map((sale) => ({ ...search, property, sale })),
      );
    case "energy":
      return properties.map((property) => ({ ...search, property }));
    case "rents":
      return segments.map((segment) => ({ ...search, segment }));
    default:
      return [];
  }
}

function ThemeControls({
  entry,
  search,
  onSelect,
}: {
  entry: TerritoryThemeEntry;
  search: ExplorerSearch;
  onSelect: (search: ExplorerSearch) => void;
}) {
  const choices = sliceChoices(search);

  return (
    <div className="flex min-w-0 max-w-full items-center justify-between gap-1 sm:gap-3">
      {choices.length > 0 && entry.publication && (
        <Select
          value={formatDimensions(dimensions(search))}
          onValueChange={(value) => {
            const choice = choices.find(
              (item) => formatDimensions(dimensions(item)) === value,
            );

            if (choice) onSelect(choice);
          }}
        >
          <SelectTrigger
            className="min-w-0 max-w-full"
            aria-label="Type de logement et de transaction"
          >
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {choices.map((item) => {
              const label = formatDimensions(dimensions(item));

              return (
                <SelectItem key={label} value={label}>
                  {label}
                </SelectItem>
              );
            })}
          </SelectContent>
        </Select>
      )}
      <Sources theme={entry} />
    </div>
  );
}

function SalesFacts({ observation }: { observation: ThemeObservation }) {
  const { median_price, median_surface, sales_count } = observation.values;

  return (
    <dl className="flex flex-wrap gap-x-8 gap-y-3 border-t pt-4 sm:justify-between">
      {(
        [
          ["Prix médian", median_price, "€"],
          ["Surface médiane", median_surface, "m²"],
          ["Ventes", sales_count, ""],
        ] as const
      ).map(([label, value, unit]) => (
        <div key={label} className="grid gap-1">
          <dt className="text-xs text-muted-foreground">{label}</dt>
          <dd className="text-lg font-semibold tracking-tight tabular-nums">
            {typeof value === "number"
              ? countFormat.format(value) + " " + unit
              : "Non disponible"}
          </dd>
        </div>
      ))}
    </dl>
  );
}

export function ProfileIndicators({
  entry,
  territory,
  search,
  onSelect,
}: {
  entry: TerritoryThemeEntry;
  territory: Territory;
  search: ExplorerSearch;
  onSelect: (search: ExplorerSearch) => void;
}) {
  const current = observationFor(entry, search);

  const history = (
    <History search={search} territories={[territory]} data={entry} />
  );

  return (
    <Card>
      <CardContent>
        <div className="grid min-w-0 grid-cols-1 gap-4 p-1 sm:p-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="flex min-w-0 flex-wrap items-center gap-2 text-lg font-semibold tracking-tight wrap-anywhere">
              {shortName(entry.label)}
              {entry.year && <Badge variant="secondary">{entry.year}</Badge>}
            </h2>
            <ThemeControls entry={entry} search={search} onSelect={onSelect} />
          </div>
          {!current ? (
            <>
              <Empty>
                <EmptyHeader>
                  <EmptyTitle>
                    {entry.status === "unpublished"
                      ? "Ce thème n’a pas encore été publié."
                      : "Aucune donnée pour ce territoire et ces critères."}
                  </EmptyTitle>
                </EmptyHeader>
              </Empty>
              {history}
            </>
          ) : (
            <Tabs defaultValue="overview">
              <TabsList aria-label="Vue des indicateurs">
                <TabsTrigger value="overview">
                  <ChartLineIcon />
                  Synthèse
                </TabsTrigger>
                <TabsTrigger value="details">
                  <ListBulletsIcon />
                  Chiffres détaillés
                </TabsTrigger>
              </TabsList>
              <TabsContent value="overview">
                <div className="grid grid-cols-1 gap-4 pt-3">
                  <div>
                    <div className="text-sm text-muted-foreground">
                      {metricLabel(entry.theme)}
                    </div>
                    <div className="mt-1 text-3xl font-semibold tracking-tight tabular-nums sm:text-4xl">
                      {formatMetric(entry.theme, current)}
                    </div>
                  </div>
                  {isLowCount(entry.theme, current) && (
                    <Badge variant="outline">Faible effectif</Badge>
                  )}
                  {entry.theme === "rents" && (
                    <span className="text-xs text-muted-foreground">
                      Estimation ·{" "}
                      {formatIndicator(
                        { code: "estimated_on", unit: "" },
                        current.values.estimated_on,
                      )}
                    </span>
                  )}
                  {(entry.publication?.years.length ?? 0) > 1 && (
                    <ProfileTimeline
                      entry={entry}
                      territory={territory}
                      search={search}
                    />
                  )}
                  {entry.theme === "sales" ? (
                    <SalesFacts observation={current} />
                  ) : (
                    <>
                      <ThemeCharts theme={entry.theme} observation={current} />
                      <IndicatorTable
                        data={entry}
                        columns={[{ territory, observation: current }]}
                      />
                    </>
                  )}
                </div>
              </TabsContent>
              <TabsContent value="details">
                <div className="grid grid-cols-1 gap-4 pt-3">
                  <IndicatorTable
                    data={entry}
                    columns={[{ territory, observation: current }]}
                  />
                  {history}
                </div>
              </TabsContent>
            </Tabs>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
