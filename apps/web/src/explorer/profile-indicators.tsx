import type {
  Territory,
  TerritoryThemeEntry,
  ThemeObservation,
} from "@homepedia/api-client";
import { useState } from "react";
import { ChartLineIcon } from "@phosphor-icons/react/ChartLine";
import { ListBulletsIcon } from "@phosphor-icons/react/ListBullets";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { Empty, EmptyHeader, EmptyTitle } from "@/components/ui/empty";

import { FilterControls } from "./filters";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { HistoryData, IndicatorTable, useHistoryQueries } from "./detail-data";
import { observationFor } from "./detail-summary";
import { countFormat } from "./format";
import {
  formatIndicator,
  formatMetric,
  isLowCount,
  metricLabel,
} from "./metrics";
import { ProfileTimeline, HistoryStatus } from "./profile-timeline";
import type { ExplorerSearch } from "./search";
import { ThemeCharts } from "./theme-charts";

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
  titlePicker,
  entry,
  territory,
  search,
  onSelect,
}: {
  entry: TerritoryThemeEntry;
  titlePicker: React.ReactNode;
  territory: Territory;
  search: ExplorerSearch;
  onSelect: (search: ExplorerSearch) => void;
}) {
  const [tab, setTab] = useState("overview");
  const years = entry.publication?.years ?? [];
  const historyTab = years.length > 1;

  const latest = observationFor(entry, search);

  const period =
    search.period != null && years.includes(search.period)
      ? search.period
      : (latest?.year ?? entry.year ?? years[0]);

  const queries = useHistoryQueries({
    search,
    territories: historyTab ? [territory] : [],
    data: entry,
  });

  const historical = historyTab && period !== latest?.year;

  const current = historical
    ? queries
        .flatMap((query) => query.data?.items ?? [])
        .find((item) => item.year === period)
    : latest;

  return (
    <Card>
      <CardContent>
        <div className="grid min-w-0 grid-cols-1 gap-4 p-1 sm:p-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            {titlePicker}
            {entry.publication && (
              <FilterControls
                search={{ ...search, period }}
                years={years}
                update={(patch) => onSelect({ ...search, ...patch })}
              />
            )}
          </div>
          <Tabs
            value={tab === "details" && !current ? "overview" : tab}
            onValueChange={setTab}
          >
            {(current || historyTab) && (
              <TabsList aria-label="Vue des indicateurs">
                <TabsTrigger value="overview">
                  {!historyTab && <ChartLineIcon />}
                  Synthèse
                </TabsTrigger>
                {current && (
                  <TabsTrigger value="details">
                    {!historyTab && <ListBulletsIcon />}
                    {historyTab ? "Détails" : "Chiffres détaillés"}
                  </TabsTrigger>
                )}
                {historyTab && (
                  <TabsTrigger value="history">Historique</TabsTrigger>
                )}
              </TabsList>
            )}
            {historyTab && (
              <TabsContent value="history">
                <HistoryData
                  search={search}
                  territories={[territory]}
                  data={entry}
                />
              </TabsContent>
            )}
            <TabsContent value="overview">
              {historical &&
              queries.some((query) => query.isPending || query.isError) ? (
                <HistoryStatus queries={queries} />
              ) : !current ? (
                <Empty>
                  <EmptyHeader>
                    <EmptyTitle>
                      {entry.status === "unpublished"
                        ? "Ce thème n’a pas encore été publié."
                        : "Aucune donnée pour ce territoire et ces critères."}
                    </EmptyTitle>
                  </EmptyHeader>
                </Empty>
              ) : (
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
                  {historyTab && (
                    <ProfileTimeline
                      entry={entry}
                      queries={queries}
                      period={current.year}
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
              )}
            </TabsContent>
            {current && (
              <TabsContent value="details">
                <div className="grid grid-cols-1 gap-4 pt-3">
                  <IndicatorTable
                    data={entry}
                    columns={[{ territory, observation: current }]}
                  />
                </div>
              </TabsContent>
            )}
          </Tabs>
        </div>
      </CardContent>
    </Card>
  );
}
