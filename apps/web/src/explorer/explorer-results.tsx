import { useQuery } from "@tanstack/react-query";
import { lazy, Suspense, useDeferredValue } from "react";
import { Button } from "@/components/ui/button";
import { indicatorOptions, PAGE_SIZE, territoriesOptions } from "./api";
import type { SalesObservation } from "@homepedia/api-client";
import { normalizeCommuneQuery, type ExplorerSearch } from "./search";
import { ResultsPagination, TerritoryResults } from "./territory-results";

const TerritoryMap = lazy(() => import("./territory-map"));

interface ExplorerResultsProps {
  search: ExplorerSearch;
  period: number | undefined;
  update: (patch: Partial<ExplorerSearch>) => void;
  cataloguePending: boolean;
  catalogueFailed: boolean;
}

export function ExplorerResults({
  search,
  period,
  update,
  cataloguePending,
  catalogueFailed,
}: ExplorerResultsProps) {
  const currentKeyword = normalizeCommuneQuery(search.q);
  const keyword = useDeferredValue(currentKeyword);

  const territoriesQuery = useQuery({
    ...territoriesOptions(search, keyword),
    retry: false,
  });

  const territories = territoriesQuery.data?.items ?? [];
  const codes = territories.map(({ code }) => code);

  const indicators = useQuery({
    ...indicatorOptions(codes, period, search),
    enabled: codes.length > 0 && period !== undefined,
    retry: false,
  });

  const observations = new Map<string, SalesObservation>(
    indicators.data?.items.map((observation) => [
      observation.code,
      observation,
    ]),
  );

  const isPending = territoriesQuery.isPending || keyword !== currentKeyword;

  const indicatorsPending =
    cataloguePending || (indicators.isPending && indicators.isFetching);

  const indicatorsFailed = catalogueFailed || indicators.isError;
  const total = territoriesQuery.data?.total ?? 0;
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));

  function select(code: string) {
    update({ selected: code === search.selected ? undefined : code });
  }

  function toggle(code: string) {
    if (search.compare.includes(code)) {
      update({ compare: search.compare.filter((item) => item !== code) });
    } else if (search.compare.length < 4) {
      update({ compare: [...search.compare, code] });
    }
  }

  return (
    <div className="explorer-grid">
      <section
        className="explorer-results"
        aria-labelledby="results-heading"
        aria-busy={isPending || indicatorsPending}
      >
        <div className="explorer-section-heading">
          <h2 id="results-heading">Communes</h2>
          <label className="explorer-order">
            <span className="sr-only">Trier les communes</span>
            <select
              value={search.sort}
              onChange={(event) => {
                const value = event.target.value;

                if (
                  value === "name" ||
                  value === "code" ||
                  value === "population"
                ) {
                  update({
                    sort: value,
                    order: value === "population" ? "desc" : "asc",
                    page: 1,
                  });
                }
              }}
            >
              <option value="name">Nom</option>
              <option value="code">Code INSEE</option>
              <option value="population">Population décroissante</option>
            </select>
          </label>
        </div>
        {isPending && (
          <p className="explorer-notice" role="status">
            Recherche des communes…
          </p>
        )}
        {territoriesQuery.isError && (
          <div className="explorer-notice" role="alert">
            <p>La liste des communes est indisponible.</p>
            <Button
              type="button"
              variant="outline"
              onClick={() => void territoriesQuery.refetch()}
            >
              Réessayer
            </Button>
          </div>
        )}
        {indicators.isError && (
          <div className="explorer-notice" role="alert">
            <p>Les indicateurs de ventes sont indisponibles.</p>
            <Button
              type="button"
              variant="outline"
              onClick={() => void indicators.refetch()}
            >
              Réessayer
            </Button>
          </div>
        )}
        {territoriesQuery.isSuccess && !isPending && (
          <>
            {total === 0 && (
              <div className="explorer-notice">
                <p>Aucune commune ne correspond à ces filtres.</p>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() =>
                    update({ q: undefined, department: undefined, page: 1 })
                  }
                >
                  Effacer la recherche
                </Button>
              </div>
            )}
            {total > 0 && search.page > pageCount && (
              <div className="explorer-notice">
                <p>Cette page de résultats n’existe plus.</p>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => update({ page: pageCount })}
                >
                  Voir la dernière page
                </Button>
              </div>
            )}
            {territories.length > 0 && (
              <TerritoryResults
                territories={territories}
                observations={observations}
                selected={search.selected}
                comparison={search.compare}
                onSelect={select}
                onToggle={toggle}
                indicatorsPending={indicatorsPending || indicatorsFailed}
              />
            )}
            {search.page <= pageCount && (
              <ResultsPagination
                page={search.page}
                pageCount={pageCount}
                total={total}
                update={update}
              />
            )}
          </>
        )}
      </section>
      <div id="explorer-map">
        <Suspense
          fallback={
            <p className="explorer-loading explorer-notice" role="status">
              Chargement de la carte…
            </p>
          }
        >
          <TerritoryMap
            territories={isPending ? [] : territories}
            observations={observations}
            selected={search.selected}
            onSelect={select}
            busy={isPending || indicatorsPending}
            missingIndicators={indicatorsFailed}
            territoriesFailed={territoriesQuery.isError}
          />
        </Suspense>
      </div>
    </div>
  );
}
