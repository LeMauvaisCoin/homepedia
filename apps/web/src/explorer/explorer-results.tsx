import type { ThemeSummary } from "@homepedia/api-client";
import { SortAscendingIcon } from "@phosphor-icons/react/SortAscending";
import { SortDescendingIcon } from "@phosphor-icons/react/SortDescending";
import { lazy, Suspense, useState } from "react";
import { Button } from "@/components/ui/button";
import { ItemGroup } from "@/components/ui/item";
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
} from "@/components/ui/dropdown-menu";
import { Empty, EmptyTitle } from "@/components/ui/empty";
import {
  Pagination,
  PaginationContent,
  PaginationItem,
} from "@/components/ui/pagination";
import { Skeleton } from "@/components/ui/skeleton";
import { env } from "@/env";
import { dimensions } from "./api";
import { countFormat } from "./format";
import { formatDimensions, metricLabel } from "./metrics";
import type { ExplorerSearch } from "./search";
import { TerritoryRow } from "./territory-results";
import { levels } from "./themes";
import { useResults } from "./use-results";

const MapView = lazy(() =>
  env.VITE_MAPBOX_TOKEN ? import("./hosted-map") : import("./territory-map"),
);

interface ResultsProps {
  search: ExplorerSearch;
  theme?: ThemeSummary;
  full: boolean;
  update: (patch: Partial<ExplorerSearch>, replace?: boolean) => void;
  onToggle: (code: string) => void;
  onShowList: () => void;
}

function Sorting({
  search,
  theme,
  update,
}: Pick<ResultsProps, "search" | "theme" | "update">) {
  const { sort, order } = search;

  const options = {
    population: "Population",
    name: "Nom",
    code: "Code INSEE",
    metric: metricLabel(search.theme),
  };

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="outline"
          size="control"
          aria-label="Trier les territoires"
        >
          {order === "asc" ? <SortAscendingIcon /> : <SortDescendingIcon />}
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-60">
        <DropdownMenuRadioGroup
          value={sort}
          onValueChange={(value) => {
            if (
              value === "population" ||
              value === "code" ||
              value === "name" ||
              value === "metric"
            )
              update({
                sort: value,
                order: value === "name" || value === "code" ? "asc" : "desc",
                page: 1,
                selected: undefined,
              });
          }}
        >
          {Object.entries(options).map(([id, label]) => (
            <DropdownMenuRadioItem
              key={id}
              value={id}
              disabled={
                id === "metric" &&
                Boolean(!theme?.publication || search.q || search.department)
              }
            >
              {label}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
        <DropdownMenuSeparator />
        <DropdownMenuRadioGroup
          value={order}
          onValueChange={(value) =>
            update({
              order: value === "asc" ? "asc" : "desc",
              page: 1,
              selected: undefined,
            })
          }
        >
          <DropdownMenuRadioItem value="asc">Croissant</DropdownMenuRadioItem>
          <DropdownMenuRadioItem value="desc">
            Décroissant
          </DropdownMenuRadioItem>
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

export function ExplorerResults({
  search,
  theme,
  full,
  update,
  onToggle,
  onShowList,
}: ResultsProps) {
  const result = useResults(search, theme);

  const {
    territories,
    observations,
    year,
    limit,
    total,
    loading,
    failed,
    missing,
    pending,
    retry,
  } = result;

  const { page, level } = search;
  const label = levels[level];
  const pages = Math.ceil((total ?? 0) / limit);

  const [collapsed, setCollapsed] = useState(false);

  const selected =
    territories.find((item) => item.code === search.selected) ??
    (collapsed ? undefined : territories[0]);

  function select(code: string) {
    const clear = !full && selected?.code === code;
    setCollapsed(clear);
    update({ selected: clear ? undefined : code });

    if (full) onShowList();
  }

  const count =
    total == null
      ? label
      : countFormat.format(total) +
        " " +
        (total === 1 ? label.slice(0, -1) : label).toLowerCase();

  return (
    <div
      className={
        full
          ? "h-full"
          : "flex h-full flex-col md:grid md:grid-cols-split md:grid-rows-1"
      }
    >
      {!full && (
        <section
          aria-label="Résultats"
          className="@container order-last flex min-h-0 flex-1 flex-col border-r md:order-first"
        >
          <div className="flex shrink-0 items-center justify-between gap-2 border-b px-5 py-3.5">
            <div>
              <h1 className="text-lg font-semibold tracking-tight">
                {metricLabel(search.theme)}
              </h1>
              <p role="status" className="mt-1 text-xs text-body">
                {[
                  count,
                  year ?? (theme ? "Non publié" : undefined),
                  formatDimensions(dimensions(search)),
                  search.sort === "metric" && "Données publiées",
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
            </div>
            <Sorting theme={theme} search={search} update={update} />
          </div>
          <div
            className="min-h-0 flex-1 overflow-y-auto overscroll-contain"
            key={[
              page,
              search.q,
              level,
              search.department,
              search.sort,
              search.order,
            ].join("-")}
          >
            {loading ? (
              <div className="grid gap-4 p-5">
                <p role="status">Recherche des territoires…</p>
                {[1, 2, 3, 4].map((i) => (
                  <Skeleton key={i} className="h-14" />
                ))}
              </div>
            ) : failed ? (
              <Empty>
                <EmptyTitle>
                  La liste des territoires est indisponible.
                </EmptyTitle>
                <Button onClick={retry}>Réessayer</Button>
              </Empty>
            ) : !territories.length ? (
              <Empty>
                <EmptyTitle>
                  {page > 1
                    ? "Cette page ne contient aucun résultat."
                    : "Aucun territoire ne correspond à ces filtres."}
                </EmptyTitle>
                <Button
                  variant="outline"
                  onClick={() =>
                    update({
                      q: undefined,
                      department: undefined,
                      page: 1,
                      sort: "population",
                      selected: undefined,
                    })
                  }
                >
                  Effacer la recherche
                </Button>
              </Empty>
            ) : (
              <>
                {missing && (
                  <div role="alert" className="px-5 py-2 text-sm">
                    Indicateurs indisponibles.{" "}
                    <Button variant="link" onClick={retry}>
                      Réessayer
                    </Button>
                  </div>
                )}
                <ItemGroup>
                  {territories.map((territory) => (
                    <TerritoryRow
                      key={territory.code}
                      territory={territory}
                      search={search}
                      active={selected?.code === territory.code}
                      onSelect={select}
                      onToggle={onToggle}
                      entries={result.series(territory.code)}
                      pending={pending || !theme}
                    />
                  ))}
                </ItemGroup>
              </>
            )}
          </div>
          {pages > 1 && (
            <div className="border-t py-2">
              <Pagination aria-label="Pages de résultats">
                <PaginationContent>
                  <PaginationItem>
                    <Button
                      variant="ghost"
                      disabled={page <= 1}
                      onClick={() =>
                        update({ page: page - 1, selected: undefined })
                      }
                    >
                      Précédent
                    </Button>
                  </PaginationItem>
                  <PaginationItem>
                    <span className="px-2 text-sm tabular-nums">
                      {page} sur {pages}
                    </span>
                  </PaginationItem>
                  <PaginationItem>
                    <Button
                      variant="ghost"
                      disabled={page >= pages}
                      onClick={() =>
                        update({ page: page + 1, selected: undefined })
                      }
                    >
                      Suivant
                    </Button>
                  </PaginationItem>
                </PaginationContent>
              </Pagination>
            </div>
          )}
        </section>
      )}
      <div
        id="explorer-map"
        className={
          full ? "relative h-full" : "relative h-2/5 min-h-0 shrink-0 md:h-full"
        }
      >
        <Suspense fallback={<Skeleton className="size-full" />}>
          <MapView
            territories={territories}
            selected={selected}
            theme={search.theme}
            observations={observations}
            onSelect={select}
          />
        </Suspense>
        {!territories.length && !loading && (
          <div
            role="status"
            className="pointer-events-none absolute bottom-6 left-4 rounded-lg bg-background px-3 py-2 text-sm shadow-sm"
          >
            {failed
              ? "Les territoires de la carte sont indisponibles."
              : "Aucun territoire à placer sur la carte."}
          </div>
        )}
      </div>
    </div>
  );
}
