import type { TerritoryProfile, ThemeComparison } from "@homepedia/api-client";
import { compareThemeTerritoriesOptions } from "@homepedia/api-client/react-query";
import { ArrowLeftIcon } from "@phosphor-icons/react/ArrowLeft";
import { WarningCircleIcon } from "@phosphor-icons/react/WarningCircle";
import { XIcon } from "@phosphor-icons/react/X";
import { useQueries, useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useState } from "react";
import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from "recharts";
import { Alert, AlertAction, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ButtonGroup } from "@/components/ui/button-group";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/ui/chart";
import {
  Empty,
  EmptyDescription,
  EmptyHeader,
  EmptyTitle,
} from "@/components/ui/empty";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { DataTable, dataTableColumns } from "@/components/ui/data-table";
import { dimensions, profileOptions } from "./api";
import { formatAxis, History, IndicatorTable } from "./detail-data";
import {
  comparisonHighlights,
  HighlightValue,
  observationFor,
} from "./detail-summary";
import {
  formatDimensions,
  formatIndicator,
  metricLabel,
  metricValue,
  ratios,
  primaryIndicator,
} from "./metrics";
import type { ExplorerSearch } from "./search";
import { levels } from "./themes";

interface ComparisonProps {
  search: ExplorerSearch;
  onRemove: (code: string) => void;
  onExplore: () => void;
}

function ComparisonChart({ data }: { data: ThemeComparison }) {
  const [width, setWidth] = useState(320);

  const [selected, setSelected] = useState<string>(
    primaryIndicator(data.theme),
  );

  const options = data.indicators.filter(({ code }) =>
    data.items.some(
      ({ observation }) => typeof observation?.values[code] === "number",
    ),
  );

  const indicator = options.find(({ code }) => code === selected) ?? options[0];

  if (!indicator) return null;

  const rows = data.items.map(({ territory, observation }) => ({
    code: territory.code,
    name: territory.name,
    value: observation?.values[indicator.code] ?? null,
  }));

  const horizontal = rows.some(
    (row) => row.name.length * 8 + 16 > (width - 64) / rows.length,
  );

  const labelWidth = Math.min(168, Math.floor(width * 0.4));

  function territoryLabel(code: string) {
    const name = rows.find((row) => row.code === code)?.name ?? code;

    const duplicate = rows.some(
      (row) => row.code !== code && row.name === name,
    );

    const label = duplicate ? name + " (" + code + ")" : name;
    const limit = Math.floor(labelWidth / 7);

    if (!horizontal || label.length <= limit) return label;

    return duplicate ? code : label.slice(0, limit - 1) + "…";
  }

  return (
    <figure className="grid grid-cols-1 gap-4">
      <figcaption className="flex flex-wrap items-center gap-2">
        <Select value={indicator.code} onValueChange={setSelected}>
          <SelectTrigger
            aria-label="Indicateur du graphique"
            className="max-w-full"
          >
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {options.map(({ code, label }) => (
              <SelectItem key={code} value={code}>
                {label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        {indicator.unit && (
          <span className="text-muted-foreground">{indicator.unit}</span>
        )}
      </figcaption>
      <ChartContainer
        className="h-52 w-full"
        onChartResize={setWidth}
        config={{ value: { label: indicator.label, color: "var(--chart-4)" } }}
      >
        <BarChart
          data={rows}
          layout={horizontal ? "vertical" : "horizontal"}
          accessibilityLayer
        >
          <CartesianGrid vertical={horizontal} horizontal={!horizontal} />
          {horizontal ? (
            <XAxis
              type="number"
              tickFormatter={formatAxis}
              tickLine={false}
              axisLine={false}
              minTickGap={12}
            />
          ) : (
            <XAxis
              dataKey="code"
              tickFormatter={territoryLabel}
              interval={0}
              tickLine={false}
              axisLine={false}
            />
          )}
          {horizontal ? (
            <YAxis
              type="category"
              dataKey="code"
              tickFormatter={territoryLabel}
              interval={0}
              width={labelWidth}
              tickLine={false}
              axisLine={false}
            />
          ) : (
            <YAxis
              tickFormatter={formatAxis}
              tickLine={false}
              axisLine={false}
            />
          )}
          <ChartTooltip
            isAnimationActive={false}
            content={
              <ChartTooltipContent
                labelFormatter={(code) =>
                  rows.find((row) => row.code === code)?.name
                }
                formatter={(value) =>
                  formatIndicator(
                    indicator,
                    typeof value === "number" ? value : null,
                  )
                }
              />
            }
          />
          <Bar
            dataKey="value"
            fill="var(--chart-4)"
            maxBarSize={horizontal ? 26 : 64}
            radius={horizontal ? [0, 5, 5, 0] : [5, 5, 0, 0]}
            isAnimationActive={false}
          />
        </BarChart>
      </ChartContainer>
    </figure>
  );
}

const summaryColumn = dataTableColumns<(typeof comparisonHighlights)[number]>();

function summaryColumns(profiles: TerritoryProfile[], search: ExplorerSearch) {
  return summaryColumn.columns([
    summaryColumn.accessor("label", {
      header: "Thème",
      meta: { rowHeader: true },
      cell: ({ row }) => {
        const { theme, label, icon: Icon } = row.original;

        const years = new Set(
          profiles.flatMap((profile) => {
            const entry = profile.themes.find((item) => item.theme === theme);

            const observation = entry && observationFor(entry, search);

            return observation ? [observation.year] : [];
          }),
        );

        return (
          <>
            <span className="flex items-center gap-2 max-sm:max-w-24 max-sm:whitespace-normal">
              <Icon
                className="hidden size-4 shrink-0 text-atlas sm:block"
                weight="duotone"
              />
              {label}
            </span>
            {years.size > 1 && (
              <Badge
                variant="outline"
                className="max-sm:h-auto max-sm:max-w-24 max-sm:whitespace-normal"
              >
                <WarningCircleIcon />
                Années différentes
              </Badge>
            )}
          </>
        );
      },
    }),
    ...profiles.map((profile) =>
      summaryColumn.accessor(
        ({ theme }) => {
          const entry = profile.themes.find((item) => item.theme === theme);
          const observation = entry && observationFor(entry, search);

          return theme === "energy" || theme === "fibre"
            ? ratios(theme, observation)[0]?.raw
            : (metricValue(theme, observation) ?? undefined);
        },
        {
          id: profile.territory.code,
          meta: { numeric: true },
          header: () => (
            <>
              {profile.territory.name}
              <span className="block text-xs text-muted-foreground">
                {profile.territory.code}
              </span>
            </>
          ),
          cell: ({ row }) => (
            <HighlightValue
              profile={profile}
              theme={row.original.theme}
              search={search}
            />
          ),
        },
      ),
    ),
  ]);
}

function ComparisonSummary({
  profiles,
  search,
}: {
  profiles: TerritoryProfile[];
  search: ExplorerSearch;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Vue d’ensemble</CardTitle>
        <CardDescription>
          Dernière année disponible pour chaque thème et chaque territoire,
          indépendamment de l’année choisie.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <DataTable
          comparison
          aria-label="Synthèse par territoire"
          filterPlaceholder="Filtrer les thèmes"
          data={comparisonHighlights}
          columns={summaryColumns(profiles, search)}
          getRowId={(row) => row.theme}
        />
      </CardContent>
    </Card>
  );
}

export default function ExplorerComparison({
  search,
  onRemove,
  onExplore,
}: ComparisonProps) {
  const enabled = search.compare.length >= 2;
  const label = levels[search.level].toLowerCase();

  const comparison = useQuery({
    ...compareThemeTerritoriesOptions({
      path: { theme: search.theme },
      query: {
        level: search.level,
        codes: search.compare,
        year: search.period,
        ...dimensions(search),
      },
    }),
    enabled,
    retry: false,
  });

  const result = comparison.data;

  const queries = useQueries({
    queries: search.compare.map((code) => profileOptions(search.level, code)),
  });

  const profiles = queries.flatMap(({ data }) => (data ? [data] : []));
  const failed = queries.filter(({ isError }) => isError);

  const title =
    profiles[0]?.themes.find((entry) => entry.theme === search.theme)?.label ??
    metricLabel(search.theme);

  return (
    <section
      className="mx-auto grid w-full grid-cols-1 max-w-7xl min-w-0 gap-4 px-3 py-4 sm:gap-5 sm:px-8 sm:py-6"
      aria-labelledby="comparison-heading"
    >
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1
          id="comparison-heading"
          className="text-xl font-semibold tracking-tight sm:text-2xl"
        >
          Comparer les {label}
        </h1>
        <Button
          variant="outline"
          size="action"
          aria-label="Retour à la carte"
          onClick={onExplore}
        >
          <ArrowLeftIcon />
          <span className="sm:hidden">Carte</span>
          <span className="hidden sm:inline">Retour à la carte</span>
        </Button>
      </header>
      <div className="grid min-w-0 grid-cols-2 gap-2 sm:flex sm:flex-wrap">
        {search.compare.map((code, index) => {
          const name =
            queries[index]?.data?.territory.name ??
            result?.items[index]?.territory.name ??
            code;

          return (
            <ButtonGroup
              key={code}
              aria-label={name}
              className="min-w-0 max-w-full max-sm:w-full"
            >
              <Button
                variant="outline"
                size="action"
                className="min-w-0 shrink justify-start max-sm:flex-1"
                asChild
              >
                <Link
                  title={name}
                  to="/territoires/$level/$code"
                  params={{ level: search.level, code }}
                  search={search}
                >
                  <span className="truncate">{name}</span>
                </Link>
              </Button>
              <Button
                size="control"
                variant="outline"
                aria-label={"Retirer " + name}
                onClick={() => onRemove(code)}
              >
                <XIcon />
              </Button>
            </ButtonGroup>
          );
        })}
      </div>
      {!enabled ? (
        <Empty>
          <EmptyHeader>
            <EmptyTitle>Sélection incomplète</EmptyTitle>
            <EmptyDescription>
              Ajoutez de deux à quatre {label} depuis la liste.
            </EmptyDescription>
          </EmptyHeader>
        </Empty>
      ) : (
        <>
          {comparison.isPending && (
            <Skeleton
              className="h-64 w-full"
              aria-label="Chargement de la comparaison"
            />
          )}
          {comparison.isError && (
            <Alert variant="destructive">
              <AlertTitle>Cette comparaison est indisponible.</AlertTitle>
              <AlertAction>
                <Button
                  variant="outline"
                  onClick={() => void comparison.refetch()}
                >
                  Réessayer
                </Button>
              </AlertAction>
            </Alert>
          )}
          {result && (
            <Card>
              <CardHeader>
                <CardTitle>{title}</CardTitle>
                <CardDescription>
                  {[
                    result.year ?? "Aucune publication active",
                    formatDimensions(result.dimensions),
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="grid grid-cols-1 gap-4">
                  <ComparisonChart key={result.theme} data={result} />
                  <IndicatorTable data={result} columns={result.items} />
                  <History
                    search={search}
                    territories={result.items.map(({ territory }) => territory)}
                    data={result}
                  />
                </div>
              </CardContent>
            </Card>
          )}
          {failed.length > 0 ? (
            <Alert variant="destructive">
              <AlertTitle>La synthèse est indisponible.</AlertTitle>
              <AlertAction>
                <Button
                  variant="outline"
                  onClick={() =>
                    failed.forEach((query) => void query.refetch())
                  }
                >
                  Réessayer
                </Button>
              </AlertAction>
            </Alert>
          ) : profiles.length === search.compare.length ? (
            <ComparisonSummary profiles={profiles} search={search} />
          ) : (
            <Skeleton
              className="h-64 w-full"
              aria-label="Chargement de la synthèse"
            />
          )}
        </>
      )}
    </section>
  );
}
