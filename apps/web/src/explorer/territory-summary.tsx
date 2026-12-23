import type { Territory, ThemeObservation } from "@homepedia/api-client";
import { ArrowRightIcon } from "@phosphor-icons/react/ArrowRight";
import { CheckCircleIcon } from "@phosphor-icons/react/CheckCircle";
import { MinusIcon } from "@phosphor-icons/react/Minus";
import { PlusIcon } from "@phosphor-icons/react/Plus";
import { Link } from "@tanstack/react-router";
import { cn } from "cn";
import { lazy, Suspense } from "react";
import { Button } from "@/components/ui/button";
import { ItemActions } from "@/components/ui/item";
import { Skeleton } from "@/components/ui/skeleton";

import type { ExplorerSearch } from "./search";
import { compactPopulation, placeName } from "./territory-format";

const Trend = lazy(() => import("./trend"));

interface SummaryProps {
  territory: Territory;

  entries: (ThemeObservation | undefined)[];
  metric: string;
  detail: string;
  low: boolean;
  active: boolean;
  compared: boolean;

  visible: boolean;
  pending: boolean;
}

export function TerritorySummary({
  territory,

  entries,
  metric,
  detail,
  low,
  active,
  compared,

  visible,
  pending,
}: SummaryProps) {
  const { name, department_code } = territory;
  const population = compactPopulation(territory.population);
  const available = Boolean(entries.at(-1));

  const title = (
    <span className="flex min-w-0 items-center gap-1.5">
      <span
        className={cn("truncate text-sm font-medium", active && "text-atlas")}
      >
        {name}
      </span>
      {department_code && (
        <span className="shrink-0 text-muted-foreground text-sm">
          ({department_code})
        </span>
      )}
      {compared && <CheckCircleIcon weight="fill" className="text-atlas" />}
    </span>
  );

  return (
    <>
      <span className="grid min-w-0 flex-1 gap-0.5 text-left">
        {title}
        {population && (
          <span className="truncate text-xs text-muted-foreground tabular-nums">
            {population}
          </span>
        )}
      </span>
      {visible && entries.length > 1 && (
        <Suspense fallback={null}>
          <Trend entries={entries} muted={!active} />
        </Suspense>
      )}
      <span className="grid max-w-1/2 gap-0.5 text-right whitespace-normal tabular-nums">
        {pending ? (
          <Skeleton className="h-5 w-20" />
        ) : (
          <span
            className={
              available
                ? "text-sm font-medium"
                : "text-xs text-muted-foreground"
            }
          >
            {metric}
          </span>
        )}
        {detail && (
          <span
            className={cn(
              "text-xs",
              low ? "text-caution" : "text-muted-foreground",
            )}
          >
            {detail}
          </span>
        )}
      </span>
    </>
  );
}

interface ActionsProps {
  territory: Territory;
  search: ExplorerSearch;
  compared: boolean;
  full: boolean;
  onToggle: (code: string) => void;
  onPrefetch: () => void;
}

export function TerritoryActions({
  territory,
  search,
  compared,
  full,
  onToggle,
  onPrefetch,
}: ActionsProps) {
  const { code } = territory;

  const label = compared
    ? "Ne plus comparer"
    : full
      ? "Comparaison complète"
      : "Comparer";

  return (
    <ItemActions className="flex-wrap justify-between">
      <Button
        variant="outline"
        size="action"
        disabled={full}
        aria-pressed={compared}
        aria-label={full ? label : `${label} ${placeName(territory)}`}
        onClick={() => onToggle(code)}
      >
        {compared ? <MinusIcon /> : !full && <PlusIcon />}
        <span className="hidden xs:inline">{label}</span>
        <span className="xs:hidden">
          {compared ? "Retirer" : full ? "Complet" : label}
        </span>
      </Button>
      <Button variant="ghost" size="action" asChild>
        <Link
          to="/territoires/$level/$code"
          params={{ level: search.level, code }}
          search={{ ...search, selected: code }}
          onFocus={onPrefetch}
          onPointerEnter={onPrefetch}
        >
          Voir la fiche
          <ArrowRightIcon />
        </Link>
      </Button>
    </ItemActions>
  );
}
