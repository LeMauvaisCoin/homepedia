import { ComparisonBar } from "./comparison-bar";
import type { ReactNode } from "react";
import type { Territory } from "@homepedia/api-client";
import { cn } from "cn";
import { ArrowsOutSimpleIcon } from "@phosphor-icons/react/ArrowsOutSimple";
import { ListBulletsIcon } from "@phosphor-icons/react/ListBullets";
import { Button } from "@/components/ui/button";
import type { ExplorerSearch } from "./search";
import { metricLabel } from "./metrics";

interface Props {
  search: ExplorerSearch;
  toolbar: ReactNode;
  map: ReactNode;
  panel: ReactNode;
  territories: Territory[];
  full: boolean;
  onToggle: (code: string) => void;
  setFull: (next: boolean) => void;
}

export function ExplorerLayout(props: Props) {
  const { toolbar, panel, map, full, search, setFull } = props;

  return (
    <div className="relative isolate flex h-full min-h-0 flex-col">
      <div className="relative flex min-h-0 flex-1 flex-col">
        {!full && (
          <div className="relative z-10 flex min-h-0 flex-col bg-background max-md:contents md:absolute md:inset-y-4 md:left-4 md:w-96 md:overflow-clip md:rounded-3xl md:shadow-xl md:ring-1 md:ring-foreground/10">
            <div className="relative z-20 shrink-0 border-b bg-background">
              {toolbar}
            </div>
            <div className="relative flex min-h-0 flex-1 flex-col bg-background max-md:order-2">
              {panel}
            </div>
          </div>
        )}
        <div
          id="explorer-map"
          className={cn(
            "relative isolate min-h-0 flex-1",
            !full &&
              "max-md:order-1 max-md:h-2/5 max-md:min-h-40 max-md:flex-none",
          )}
        >
          {map}
          <div
            className={cn(
              "absolute left-3 top-3 z-10 flex items-center gap-2 md:top-4",
              full ? "md:left-4" : "md:left-104",
            )}
          >
            <div className="rounded-xl bg-background shadow-md">
              <Button
                size="action"
                variant="ghost"
                aria-label={full ? "Afficher la liste" : "Carte seule"}
                aria-pressed={full}
                onClick={() => setFull(!full)}
              >
                {full ? <ListBulletsIcon /> : <ArrowsOutSimpleIcon />}
                <span className="hidden lg:inline">
                  {full ? "Afficher la liste" : "Carte seule"}
                </span>
              </Button>
            </div>
            <div
              className={cn(
                "pointer-events-none max-w-56 rounded-xl bg-background/95 px-3 py-2 text-xs font-medium text-body shadow-sm",
                !full && "max-md:hidden",
              )}
            >
              {search.theme === "sales"
                ? "Prix médian en €/m²"
                : metricLabel(search.theme)}
            </div>
          </div>
        </div>
      </div>
      {!!search.compare.length && (
        <div
          className={cn(
            "flex shrink-0 justify-center py-2 md:pointer-events-none md:absolute md:inset-x-4 md:bottom-5 md:z-20 md:py-0 md:*:pointer-events-auto",
            !full && "md:left-104",
          )}
        >
          <ComparisonBar {...props} />
        </div>
      )}
    </div>
  );
}
