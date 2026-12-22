import { cn } from "cn";
import type { Territory, ThemeObservation } from "@homepedia/api-client";
import { useQueryClient } from "@tanstack/react-query";
import {
  useEffect,
  useEffectEvent,
  useRef,
  useState,
  type FocusEvent,
  type PointerEvent,
} from "react";
import { Button } from "@/components/ui/button";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { Item } from "@/components/ui/item";
import { profileOptions } from "./api";
import { formatIndicator, isLowCount } from "./metrics";
import { compactPopulation, roundedMetric } from "./territory-format";
import { TerritoryActions, TerritorySummary } from "./territory-summary";
import type { ExplorerSearch } from "./search";

interface RowProps {
  territory: Territory;
  search: ExplorerSearch;
  active: boolean;
  onSelect: (code: string) => void;
  onToggle: (code: string) => void;
  entries: (ThemeObservation | undefined)[];
  pending: boolean;
  hovered?: boolean;
  onHover?: (code: string | undefined) => void;
}

export function TerritoryRow({
  territory,
  search,
  active,
  onSelect,
  onToggle,
  entries,
  pending,
  hovered = false,
  onHover,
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

  const releaseHover = useEffectEvent(() => {
    if (hovered) onHover?.(undefined);
  });

  useEffect(() => () => releaseHover(), []);

  useEffect(() => {
    if (active)
      row.current?.scrollIntoView({ block: "nearest", behavior: "instant" });
  }, [active]);

  function prefetch() {
    void client.prefetchQuery(profileOptions(level, code));
  }

  function handlePointer(event: PointerEvent<HTMLDivElement>) {
    if (event.pointerType === "touch") return;

    onHover?.(event.type === "pointerenter" ? code : undefined);
  }

  function handleFocus(event: FocusEvent<HTMLDivElement>) {
    if (event.target.matches(":focus-visible")) onHover?.(code);
  }

  function handleBlur(event: FocusEvent<HTMLDivElement>) {
    const { currentTarget, relatedTarget } = event;

    if (
      hovered &&
      !currentTarget.contains(relatedTarget) &&
      !currentTarget.matches(":hover")
    )
      onHover?.(undefined);
  }

  const metric = roundedMetric(theme, observation);

  const description = [
    department_code && "Département " + department_code,
    "INSEE " + code,
    metric,
    detail,
    compactPopulation(population),
    selected && "Dans la comparaison",
  ];

  return (
    <Collapsible asChild open={active} onOpenChange={() => onSelect(code)}>
      <Item
        variant="territory"
        size="row"
        role="listitem"
        ref={row}
        onPointerEnter={handlePointer}
        onPointerLeave={handlePointer}
        onFocus={handleFocus}
        onBlur={handleBlur}
      >
        <span
          aria-hidden
          className={cn(
            "pointer-events-none absolute inset-x-2 inset-y-1 -z-10 rounded-xl bg-accent pointer-action:motion-safe:transition-opacity pointer-action:motion-safe:duration-100",
            (!hovered || active) && "opacity-0",
          )}
        />
        <CollapsibleTrigger asChild>
          <Button
            variant="territory"
            size="row"
            className="min-h-14"
            aria-label={name}
            aria-description={description.filter(Boolean).join(" · ")}
            aria-pressed={active}
          >
            <TerritorySummary
              territory={territory}
              entries={entries}
              metric={metric}
              detail={detail}
              low={low}
              active={active}
              compared={selected}
              visible={visible}
              pending={pending}
            />
          </Button>
        </CollapsibleTrigger>
        <CollapsibleContent className="w-full">
          <TerritoryActions
            territory={territory}
            search={search}
            compared={selected}
            full={full}
            onToggle={onToggle}
            onPrefetch={prefetch}
          />
        </CollapsibleContent>
      </Item>
    </Collapsible>
  );
}
