import type {
  IndicatorDefinition,
  Territory,
  TerritoryThemeEntry,
  ThemeComparison,
  ThemeObservation,
} from "@homepedia/api-client";
import { listThemeIndicatorsOptions } from "@homepedia/api-client/react-query";
import { useQueries } from "@tanstack/react-query";
import { CartesianGrid, Line, LineChart, XAxis, YAxis } from "recharts";
import { Alert, AlertAction, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/ui/chart";
import { Skeleton } from "@/components/ui/skeleton";
import { DataTable, dataTableColumns } from "@/components/ui/data-table";
import { dimensions } from "./api";
import {
  formatIndicator,
  formatMetric,
  formatObservation,
  isLowCount,
  metricLabel,
  primaryIndicator,
  ratios,
} from "./metrics";
import type { ExplorerSearch } from "./search";

type Details = TerritoryThemeEntry | ThemeComparison;

interface Column {
  territory: Territory;
  observation: ThemeObservation | undefined | null;
  status?: ThemeComparison["items"][number]["status"];
}

const indicatorColumn = dataTableColumns<{
  id: string;
  label: string;
  values: {
    value: string;
    raw: ThemeObservation["values"][string] | undefined;
  }[];
}>();

function indicatorColumns(theme: Details["theme"], columns: Column[]) {
  const compared = columns.length > 1;

  return indicatorColumn.columns([
    indicatorColumn.accessor("label", {
      header: "Indicateur",
      meta: { rowHeader: true },
      cell: ({ getValue }) => (
        <span className="block min-w-24 whitespace-normal sm:min-w-32">
          {getValue()}
        </span>
      ),
    }),
    ...columns.map(({ territory, observation, status }, index) =>
      indicatorColumn.accessor((row) => row.values[index]?.raw ?? undefined, {
        cell: ({ row }) => row.original.values[index]?.value,
        id: territory.code,
        meta: { numeric: true },
        header: () => (
          <>
            {compared ? territory.name : "Valeur"}
            {compared && (
              <span className="block text-xs text-muted-foreground">
                {territory.code}
              </span>
            )}
            {!observation && <Badge variant="outline">Données absentes</Badge>}
            {(status
              ? status === "low_count"
              : isLowCount(theme, observation)) && (
              <Badge variant="outline">Faible effectif</Badge>
            )}
          </>
        ),
      }),
    ),
  ]);
}

export function IndicatorTable({
  data,
  columns,
}: {
  data: Details;
  columns: Column[];
}) {
  const compared = columns.length > 1;

  const derived = columns.map(({ observation }) =>
    ratios(data.theme, observation),
  );

  const rows = [
    ...(derived[0] ?? []).map(({ label }, index) => ({
      id: "ratio-" + label,
      label,
      values: derived.map(
        (items) => items[index] ?? { value: "Non disponible", raw: undefined },
      ),
    })),
    ...data.indicators.map((indicator) => ({
      id: indicator.code,
      label: indicator.label,
      values: columns.map(({ observation }) => ({
        raw: observation?.values[indicator.code],
        value: formatObservation(indicator, observation),
      })),
    })),
  ];

  return (
    <DataTable
      key={data.theme}
      filterPlaceholder="Filtrer les indicateurs"
      data={rows}
      getRowId={(row) => row.id}
      columns={indicatorColumns(data.theme, columns)}
      comparison={compared}
      aria-label={
        compared
          ? data.theme === "sales"
            ? "Indicateurs de ventes comparés"
            : "Indicateurs comparés"
          : "Tous les indicateurs"
      }
    />
  );
}

interface HistoryProps {
  search: ExplorerSearch;
  territories: Territory[];
  data: Details;
}

const axisFormatter = new Intl.NumberFormat("fr-FR", { notation: "compact" });

export const formatAxis = (value: number) => axisFormatter.format(value);

export function historyRows(
  theme: Details["theme"],
  series: { code: string; key: string }[],
  years: number[],
  items: ThemeObservation[],
  indicatorCode: string = primaryIndicator(theme),
) {
  const byYear = Map.groupBy(items, (item) => item.year);

  return years.toReversed().map((year) => {
    const observations = series.map(({ code }) =>
      byYear.get(year)?.find((item) => item.code === code),
    );

    const values = Object.fromEntries(
      series.map(({ key }, index) => [
        key,
        typeof observations[index]?.values[indicatorCode] === "number"
          ? observations[index]?.values[indicatorCode]
          : null,
      ]),
    );

    return { year: String(year), observations, ...values };
  });
}

export function useHistoryQueries({ search, territories, data }: HistoryProps) {
  const { theme } = data;
  const years = data.publication?.years ?? [];
  const limit = 120;
  const pages = Math.ceil((territories.length * years.length) / limit);

  return useQueries({
    queries: Array.from({ length: pages }, (_, index) => ({
      ...listThemeIndicatorsOptions({
        path: { theme },
        query: {
          level: search.level,
          codes: territories.map((territory) => territory.code),
          ...dimensions(search),
          sort: "year",
          order: "desc",
          limit,
          offset: index * limit,
        },
      }),
      retry: false,
      staleTime: 120000,
    })),
  });
}

const historyColumn =
  dataTableColumns<ReturnType<typeof historyRows>[number]>();

function historyColumns(
  theme: Details["theme"],
  series: { code: string; label: string }[],
  selected?: IndicatorDefinition,
) {
  return historyColumn.columns([
    historyColumn.accessor("year", {
      header: "Année",
      meta: { rowHeader: true },
    }),
    ...series.map(({ code, label }, index) =>
      historyColumn.accessor(
        (row) =>
          row.observations[index]?.values[
            selected?.code ?? primaryIndicator(theme)
          ] ?? undefined,
        {
          id: code,
          header: label,
          meta: { numeric: true },
          cell: ({ row }) => {
            const observation = row.original.observations[index];

            return (
              <>
                {selected
                  ? formatObservation(selected, observation)
                  : formatMetric(theme, observation)}
                {theme === "rents" && observation && (
                  <span className="block text-xs text-muted-foreground">
                    {formatIndicator(
                      { code: "estimated_on", unit: "" },
                      observation.values.estimated_on,
                    )}
                  </span>
                )}
                {isLowCount(theme, observation) && (
                  <Badge variant="outline">Faible effectif</Badge>
                )}
              </>
            );
          },
        },
      ),
    ),
  ]);
}

export const historyColors = [
  "var(--color-atlas)",
  "var(--color-ocean)",
  "var(--color-orchid)",
  "var(--color-lagoon)",
];

export function HistoryData({
  search,
  territories,
  data,
  selected,
}: HistoryProps & {
  selected?: IndicatorDefinition;
}) {
  const { theme } = data;
  const years = data.publication?.years ?? [];
  const queries = useHistoryQueries({ search, territories, data });

  if (queries.some((query) => query.isPending))
    return (
      <Skeleton
        className="h-64 w-full"
        aria-label="Chargement de l’historique"
      />
    );

  const failed = queries.filter((query) => query.isError);

  if (failed.length > 0) {
    return (
      <Alert variant="destructive">
        <AlertTitle>Historique indisponible</AlertTitle>
        <AlertAction>
          <Button
            variant="outline"
            onClick={() => failed.forEach((query) => void query.refetch())}
          >
            Réessayer
          </Button>
        </AlertAction>
      </Alert>
    );
  }

  const items = queries.flatMap((query) => query.data?.items ?? []);

  if (!items.length) return <p>Aucune donnée pour ces critères.</p>;

  const series = territories.map(({ code, name }, index) => ({
    code,
    key: "series" + index,
    label:
      selected && territories.filter((t) => t.name === name).length === 1
        ? name
        : name + " (" + code + ")",
    color: historyColors[index] ?? historyColors[0],
  }));

  const rows = historyRows(theme, series, years, items, selected?.code);

  const indicator =
    selected ??
    data.indicators.find(
      (definition) => definition.code === primaryIndicator(theme),
    );

  return (
    <figure className="grid grid-cols-1 gap-3 pt-4">
      {!selected && (
        <figcaption className="font-medium">
          {metricLabel(theme)} {indicator?.unit && "(" + indicator.unit + ")"}
        </figcaption>
      )}
      {items.some(
        (item) =>
          typeof item.values[indicator?.code ?? primaryIndicator(theme)] ===
          "number",
      ) ? (
        <ChartContainer
          className="h-64 w-full"
          config={Object.fromEntries(
            series.map(({ key, label, color }) => [key, { label, color }]),
          )}
        >
          <LineChart data={rows} accessibilityLayer>
            <CartesianGrid vertical={false} />
            <XAxis dataKey="year" axisLine={false} tickLine={false} />
            <YAxis
              tickFormatter={formatAxis}
              axisLine={false}
              tickLine={false}
            />
            <ChartTooltip
              isAnimationActive={false}
              content={
                <ChartTooltipContent
                  formatter={
                    theme === "consumption" && indicator
                      ? (_, name, item) => {
                          const index = series.findIndex(
                            ({ key }) => key === item.dataKey,
                          );

                          const row = rows.find(
                            (point) => point === item.payload,
                          );

                          return (
                            (series[index]?.label ?? String(name)) +
                            " · " +
                            formatObservation(
                              indicator,
                              row?.observations[index],
                            )
                          );
                        }
                      : undefined
                  }
                />
              }
            />
            {series.length > 1 && (
              <ChartLegend content={<ChartLegendContent />} />
            )}
            {series.map(({ key, color }) => (
              <Line
                key={key}
                dataKey={key}
                stroke={color}
                strokeWidth={2}
                dot={{ r: 3 }}
                isAnimationActive={false}
              />
            ))}
          </LineChart>
        </ChartContainer>
      ) : (
        <p>Aucune valeur publiée pour cet indicateur.</p>
      )}
      <DataTable
        comparison={series.length > 1}
        aria-label="Historique par année"
        filterPlaceholder="Filtrer par année"
        data={rows.toReversed()}
        columns={historyColumns(theme, series, selected)}
        getRowId={(row) => row.year}
      />
    </figure>
  );
}
