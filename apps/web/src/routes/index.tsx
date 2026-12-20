import { ExportIcon } from "@phosphor-icons/react/Export";
import { useQuery } from "@tanstack/react-query";
import { createFileRoute, Link } from "@tanstack/react-router";
import { lazy, Suspense, useState } from "react";
import { AccountButton, useAccount } from "@/auth";
import { ExplorerActions } from "@/components/explorer-actions";
import { ExplorerTour } from "@/components/explorer-tour";
import { Button } from "@/components/ui/button";
import { Alert, AlertAction, AlertTitle } from "@/components/ui/alert";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { Skeleton } from "@/components/ui/skeleton";
import { themesOptions } from "@/explorer/api";
import { ExplorerResults } from "@/explorer/explorer-results";
import { SearchBar, Toolbar } from "@/explorer/filters";
import { Header } from "@/explorer/header";
import {
  explorerSearchSchema,
  toggleComparison,
  type ExplorerSearch,
} from "@/explorer/search";
import { preloadAggregates } from "@/explorer/use-results";
import { Sources } from "@/explorer/sources";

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
  const { isAdmin } = useAccount();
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

  return (
    <div className={compare ? "min-h-dvh bg-paper" : "flex h-dvh flex-col"}>
      <div className="shrink-0 bg-background">
        <Header search={search}>
          {!compare && (
            <SearchBar search={search} theme={theme} update={update} />
          )}
          {!compare && <ExplorerTour />}
          {theme && (
            <div id="explorer-source">
              <Sources theme={theme} />
            </div>
          )}
          <Popover>
            <PopoverTrigger asChild>
              <Button
                variant="ghost"
                size="control"
                id="explorer-export"
                aria-label="Partager et exporter"
              >
                <ExportIcon weight="duotone" className="size-5" />
              </Button>
            </PopoverTrigger>
            <PopoverContent
              variant="account"
              aria-label="Partager et exporter"
              align="end"
              collisionPadding={12}
            >
              <AccountButton />
              {isAdmin && <Link to="/admin/collecte">Administration</Link>}
              <ExplorerActions period={period} />
            </PopoverContent>
          </Popover>
        </Header>
        <Toolbar
          themes={themes}
          theme={theme}
          search={search}
          update={update}
          full={full}
          onFull={setFull}
        />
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
                onRemove={toggle}
                onExplore={() => update({ view: "explore" })}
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
            onShowList={() => setFull(false)}
          />
        )}
      </main>
    </div>
  );
}
