import type { TerritoryProfile, ThemeSummary } from "@homepedia/api-client";
import { compareThemeTerritoriesOptions } from "@homepedia/api-client/react-query";
import { WarningCircleIcon } from "@phosphor-icons/react/WarningCircle";
import { XIcon } from "@phosphor-icons/react/X";
import { useQueries, useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { comparisonName } from "./territory-format";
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
  Empty,
  EmptyDescription,
  EmptyHeader,
  EmptyTitle,
} from "@/components/ui/empty";
import { Skeleton } from "@/components/ui/skeleton";
import { DataTable, dataTableColumns } from "@/components/ui/data-table";
import { dimensions, profileOptions } from "./api";
import { historyColors } from "./detail-data";
import { ComparisonChart } from "./comparison-chart";
import { ComparisonControls } from "./filters";
import {
  comparisonHighlights,
  HighlightValue,
  observationFor,
} from "./detail-summary";
import { metricValue, ratios } from "./metrics";
import type { ExplorerSearch } from "./search";
import { levels } from "./themes";

interface ComparisonProps {
  update: (patch: Partial<ExplorerSearch>) => void;
  theme: ThemeSummary;
  themes: ThemeSummary[];
  search: ExplorerSearch;
  onRemove: (code: string) => void;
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
  themes,
  profiles,
  search,
}: {
  themes: ThemeSummary[];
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
          data={comparisonHighlights.filter(({ theme }) =>
            themes
              .find((item) => item.theme === theme)
              ?.levels.includes(search.level),
          )}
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
  update,
  theme,
  themes,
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

  const selected = search.compare.map(
    (code, index) =>
      queries[index]?.data?.territory ??
      result?.items.find((item) => item.territory.code === code)?.territory ?? {
        code,
        name: code,
      },
  );

  const cities = (
    <div className="grid w-full min-w-0 grid-cols-2 gap-2 sm:flex sm:w-auto sm:flex-wrap">
      {selected.map((territory, index) => {
        const { code } = territory;
        const name = comparisonName(territory, selected);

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
                <svg
                  aria-hidden="true"
                  className="size-2 shrink-0"
                  viewBox="0 0 8 8"
                >
                  <circle cx="4" cy="4" r="4" fill={historyColors[index]} />
                </svg>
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
  );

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
        {cities}
      </header>
      {enabled && (
        <ComparisonControls
          search={search}
          theme={theme}
          themes={themes}
          update={update}
        />
      )}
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
            <ComparisonChart
              key={search.theme}
              search={search}
              result={result}
              update={update}
            />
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
            <ComparisonSummary
              themes={themes}
              profiles={profiles}
              search={search}
            />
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
