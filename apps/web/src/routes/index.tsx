import { useQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { lazy, Suspense, useState } from "react";

import { Button } from "@/components/ui/button";
import { Alert, AlertAction, AlertTitle } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";
import { themesOptions } from "@/explorer/api";
import { ExplorerResults } from "@/explorer/explorer-results";
import { Toolbar } from "@/explorer/filters";
import { Header } from "@/explorer/header";
import {
  explorerSearchSchema,
  toggleComparison,
  type ExplorerSearch,
} from "@/explorer/search";
import { preloadAggregates } from "@/explorer/use-results";

const Comparison = lazy(() => import("@/explorer/comparison"));

export const Route = createFileRoute("/")({
  validateSearch: explorerSearchSchema,
  beforeLoad: ({ context, search }) => {
    void preloadAggregates(context.queryClient, search);
  },
  component: ExplorerPage,
});

function ExplorerPage() {
  const search = Route.useSearch();
  const navigate = Route.useNavigate();

  const [full, setFull] = useState(false);
  const catalogue = useQuery(themesOptions());
  const themes = catalogue.data?.items ?? [];
  const theme = themes.find((item) => item.theme === search.theme);
  const period = search.period ?? theme?.publication?.years[0];
  const unsupported = theme && !theme.levels.includes(search.level);

  const unavailable =
    theme && period != null && !theme.publication?.years.includes(period);

  const compare = search.view === "compare";

  function update(patch: Partial<ExplorerSearch>, replace = false) {
    if ("q" in patch || "level" in patch) setFull(false);
    void navigate({
      search: explorerSearchSchema.parse({ ...search, ...patch }),
      replace,
      resetScroll: false,
    });
  }

  function toggle(code: string) {
    update({ compare: toggleComparison(search.compare, code) });
  }

  const toolbar = (
    <Toolbar themes={themes} theme={theme} search={search} update={update} />
  );

  return (
    <div className={compare ? "min-h-dvh bg-paper" : "flex h-dvh flex-col"}>
      <div className="shrink-0 bg-background">
        <Header
          search={search}
          theme={theme}
          update={compare ? undefined : update}
          onExplore={compare ? () => update({ view: "explore" }) : undefined}
          showList={compare ? undefined : () => setFull(false)}
        />
        {!compare && (unsupported || unavailable) && toolbar}
      </div>
      <main className="min-h-0 flex-1">
        {catalogue.isError ? (
          <Alert variant="destructive">
            <AlertTitle>Le catalogue est indisponible.</AlertTitle>
            <AlertAction>
              <Button onClick={() => void catalogue.refetch()}>
                Réessayer
              </Button>
            </AlertAction>
          </Alert>
        ) : unsupported || unavailable ? (
          <Alert>
            <AlertTitle>
              {unsupported
                ? "Ce thème est indisponible à ce niveau géographique."
                : "Aucune donnée publiée pour cette année."}
            </AlertTitle>
            <AlertAction>
              <Button
                variant="outline"
                onClick={() =>
                  update({
                    theme: unsupported ? "sales" : search.theme,
                    period: undefined,
                    page: 1,
                  })
                }
              >
                {unsupported
                  ? "Voir les ventes"
                  : "Afficher la dernière publication"}
              </Button>
            </AlertAction>
          </Alert>
        ) : compare ? (
          <Suspense fallback={<Skeleton className="h-64" />}>
            {theme ? (
              <Comparison
                search={search}
                update={update}
                themes={themes}
                theme={theme}
                onRemove={toggle}
              />
            ) : (
              <Skeleton className="h-64" />
            )}
          </Suspense>
        ) : (
          <ExplorerResults
            search={search}
            theme={theme}
            update={update}
            full={full}
            onToggle={toggle}
            toolbar={toolbar}
            setFull={setFull}
          />
        )}
      </main>
    </div>
  );
}
