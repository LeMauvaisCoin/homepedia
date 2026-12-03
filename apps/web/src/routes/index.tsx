import { useQuery } from "@tanstack/react-query";
import { createFileRoute, Link } from "@tanstack/react-router";
import { lazy, Suspense } from "react";
import { ExplorerActions } from "@/components/explorer-actions";
import { Button } from "@/components/ui/button";
import { catalogueOptions } from "@/explorer/api";
import { ExplorerResults } from "@/explorer/explorer-results";
import { ExplorerFilters } from "@/explorer/filters";
import { explorerSearchSchema, type ExplorerSearch } from "@/explorer/search";
import { ExplorerSources } from "@/explorer/sources";

const ExplorerComparison = lazy(() => import("@/explorer/comparison"));

export const Route = createFileRoute("/")({
  validateSearch: explorerSearchSchema,
  component: ExplorerPage,
});

function ExplorerPage() {
  const search = Route.useSearch();
  const navigate = Route.useNavigate();
  const catalogue = useQuery({ ...catalogueOptions, retry: false });
  const years = catalogue.data?.sales_publication?.years ?? [];
  const period = search.period ?? years[0];

  function update(patch: Partial<ExplorerSearch>, replace = false) {
    void navigate({
      search: (previous) => ({ ...previous, ...patch }),
      replace,
    });
  }

  return (
    <div className="explorer">
      <div className="explorer-intro">
        <h1>
          Les ventes immobilières, <span>commune par commune</span>
        </h1>
        <p>Explorez les prix et les volumes de vente publiés en France.</p>
      </div>
      <div className="explorer-navigation">
        <nav className="explorer-views" aria-label="Vues de l’explorateur">
          <Link
            to="/"
            search={{ ...search, view: "explore" }}
            aria-current={search.view === "explore" ? "page" : undefined}
          >
            Explorer
          </Link>
          <Link
            id="explorer-comparison"
            to="/"
            search={{ ...search, view: "compare" }}
            aria-current={search.view === "compare" ? "page" : undefined}
          >
            Comparer
            <span className="explorer-selection-count">
              {search.compare.length}/4
            </span>
          </Link>
        </nav>
        <ExplorerActions period={period} />
      </div>
      <ExplorerFilters
        search={search}
        period={period}
        years={years}
        update={update}
      />
      {search.view === "compare" ? (
        <Suspense
          fallback={
            <p className="explorer-notice" role="status">
              Chargement de la comparaison…
            </p>
          }
        >
          <ExplorerComparison
            search={search}
            period={period}
            onRemove={(code) =>
              update({
                compare: search.compare.filter((item) => item !== code),
              })
            }
            onExplore={() => update({ view: "explore" })}
          />
        </Suspense>
      ) : (
        <>
          {search.period !== undefined &&
            catalogue.isSuccess &&
            !years.includes(search.period) && (
              <div className="explorer-notice" role="status">
                <p>
                  L’année {search.period} est indisponible. Choisissez une année
                  publiée.
                </p>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => update({ period: undefined })}
                >
                  Utiliser la dernière année publiée
                </Button>
              </div>
            )}
          <ExplorerResults
            search={search}
            period={period}
            update={update}
            cataloguePending={catalogue.isPending}
            catalogueFailed={catalogue.isError}
          />
        </>
      )}
      <ExplorerSources />
    </div>
  );
}
