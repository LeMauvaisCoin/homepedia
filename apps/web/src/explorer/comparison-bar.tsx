import { comparisonName } from "./territory-format";
import { listTerritoriesOptions } from "@homepedia/api-client/react-query";
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ScalesIcon } from "@phosphor-icons/react/Scales";
import { XIcon } from "@phosphor-icons/react/X";
import type { Territory } from "@homepedia/api-client";
import { Button } from "@/components/ui/button";
import type { ExplorerSearch } from "./search";

export function ComparisonBar({
  search,
  territories,
  onToggle,
}: {
  search: ExplorerSearch;
  territories: Territory[];
  onToggle: (code: string) => void;
}) {
  const { level, compare } = search;

  const missing = compare.filter(
    (code) => !territories.some((item) => item.code === code),
  );

  const names = useQuery({
    ...listTerritoriesOptions({ query: { level, codes: missing, limit: 4 } }),
    enabled: missing.length > 0,
    staleTime: 120000,
  });

  const list = [...territories, ...(names.data?.items ?? [])].filter((item) =>
    compare.includes(item.code),
  );

  return (
    <aside
      id="explorer-comparison"
      aria-label="Sélection à comparer"
      className="relative z-10 mx-2 mt-1 flex min-w-0 items-center gap-1 rounded-2xl bg-background p-1.5 shadow-lg ring-1 ring-foreground/10 motion-safe:pointer-action:transition-opacity motion-safe:pointer-action:duration-150 motion-safe:pointer-action:ease-press motion-safe:pointer-action:starting:opacity-0 md:mx-0 md:shadow-xl"
    >
      <div className="flex min-w-0 flex-1 items-center gap-1 overflow-x-auto overscroll-contain scrollbar-none">
        {compare.map((code) => {
          const territory = list.find((item) => item.code === code);
          const name = territory ? comparisonName(territory, list) : code;

          return (
            <Button
              key={code}
              size="lg"
              variant="secondary"
              className="max-w-full"
              aria-label={"Retirer " + name + " de la comparaison"}
              onClick={() => onToggle(code)}
            >
              <span title={name} className="max-w-36 truncate">
                {name}
              </span>
              <XIcon />
            </Button>
          );
        })}
      </div>
      {compare.length > 1 ? (
        <Button asChild size="action">
          <Link
            to="/"
            search={{ ...search, view: "compare" }}
            aria-label={"Comparer " + compare.length + "/4"}
          >
            <ScalesIcon weight="duotone" className="size-4.5" />
            Comparer ({compare.length})
          </Link>
        </Button>
      ) : (
        <span
          className="max-w-1/2 px-2 text-xs font-medium text-balance text-muted-foreground"
          role="status"
        >
          Ajoutez un territoire
        </span>
      )}
    </aside>
  );
}
