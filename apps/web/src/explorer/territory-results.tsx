import type { Territory, ThemeObservation } from "@homepedia/api-client";
import { ArrowRightIcon } from "@phosphor-icons/react/ArrowRight";
import { CheckIcon } from "@phosphor-icons/react/Check";
import { CheckCircleIcon } from "@phosphor-icons/react/CheckCircle";
import { PlusIcon } from "@phosphor-icons/react/Plus";
import { MapPinIcon } from "@phosphor-icons/react/MapPin";
import { Link } from "@tanstack/react-router";
import { useQueryClient } from "@tanstack/react-query";
import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { Item, ItemActions } from "@/components/ui/item";
import { Skeleton } from "@/components/ui/skeleton";
import { profileOptions } from "./api";
import { countFormat } from "./format";
import { formatMetric, formatIndicator, isLowCount } from "./metrics";
import type { ExplorerSearch } from "./search";

const Trend = lazy(() => import("./trend"));

interface RowProps {
  territory: Territory;
  search: ExplorerSearch;
  active: boolean;
  onSelect: (code: string) => void;
  onToggle: (code: string) => void;
  entries: (ThemeObservation | undefined)[];
  pending: boolean;
}

export function TerritoryRow({
  territory,
  search,
  active,
  onSelect,
  onToggle,
  entries,
  pending,
}: RowProps) {
  const { code, name, population, department_code } = territory;
  const { compare, theme, level } = search;
  const client = useQueryClient();
  const [visible, setVisible] = useState(false);
  const row = useRef<HTMLDivElement>(null);
  const observation = entries.at(-1);
  const selected = compare.includes(code);
  const full = !selected && compare.length >= 4;
  const low = isLowCount(theme, observation);
  const count = observation?.values.sales_count;

  const sales =
    theme === "sales" && typeof count === "number"
      ? formatIndicator({ code: "sales_count", unit: "ventes" }, count)
      : undefined;

  const estimate =
    theme === "rents" && observation
      ? formatIndicator(
          { code: "estimated_on", unit: "" },
          observation.values.estimated_on,
        )
      : undefined;

  const detail = [sales, estimate, low && "Faible effectif"]
    .filter(Boolean)
    .join(" · ");

  useEffect(() => {
    const element = row.current;

    if (!element) return undefined;

    const observer = new IntersectionObserver(([entry]) =>
      setVisible(Boolean(entry?.isIntersecting)),
    );

    observer.observe(element);

    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (active)
      row.current?.scrollIntoView({ block: "nearest", behavior: "instant" });
  }, [active]);

  function prefetch() {
    void client.prefetchQuery(profileOptions(level, code));
  }

  return (
    <Collapsible asChild open={active} onOpenChange={() => onSelect(code)}>
      <Item variant="territory" size="row" role="listitem" ref={row}>
        <CollapsibleTrigger asChild>
          <Button
            variant="territory"
            size="row"
            aria-label={name}
            aria-description={[code, formatMetric(theme, observation), detail]
              .filter(Boolean)
              .join(" · ")}
            aria-pressed={active}
          >
            <span className="grid min-w-0 flex-1 gap-1 text-left">
              <span
                className={
                  active
                    ? "flex items-center gap-1 text-base font-semibold tracking-tight text-atlas"
                    : "flex items-center gap-1 text-base font-semibold tracking-tight"
                }
              >
                {active && <MapPinIcon weight="fill" />}
                <span className="truncate">{name}</span>
                {selected && (
                  <CheckCircleIcon weight="fill" className="text-atlas" />
                )}
              </span>
              <span className="truncate text-xs text-body">
                {department_code &&
                  department_code !== code &&
                  department_code + " · "}
                <span>{code}</span>
                {population != null &&
                  " · " + countFormat.format(population) + " hab."}
              </span>
            </span>
            {visible && entries.length > 1 && (
              <Suspense fallback={null}>
                <Trend entries={entries} />
              </Suspense>
            )}
            <span className="grid max-w-1/2 gap-1 text-right whitespace-normal tabular-nums">
              {pending ? (
                <Skeleton className="h-5 w-20" />
              ) : (
                <span
                  className={
                    observation
                      ? "font-semibold"
                      : "text-xs text-muted-foreground"
                  }
                >
                  {formatMetric(theme, observation)}
                </span>
              )}
              {detail && (
                <span
                  className={low ? "text-xs text-caution" : "text-xs text-body"}
                >
                  {detail}
                </span>
              )}
            </span>
          </Button>
        </CollapsibleTrigger>
        <CollapsibleContent className="w-full">
          <ItemActions>
            <Button
              size="action"
              variant="atlas"
              className="min-w-0 flex-1"
              asChild
            >
              <Link
                to="/territoires/$level/$code"
                params={{ level, code }}
                search={{ ...search, selected: code }}
                onFocus={prefetch}
                onPointerEnter={prefetch}
              >
                Voir la fiche
                <ArrowRightIcon />
              </Link>
            </Button>
            <Button
              variant="outline"
              size="action"
              disabled={full}
              aria-pressed={selected}
              aria-label={(selected ? "Retirer " : "Comparer ") + name}
              onClick={() => onToggle(code)}
            >
              {selected ? <CheckIcon /> : <PlusIcon />}
              {selected ? "Ajouté" : full ? "4 sur 4" : "Ajouter"}
            </Button>
          </ItemActions>
        </CollapsibleContent>
      </Item>
    </Collapsible>
  );
}
