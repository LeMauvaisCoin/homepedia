import { ColumnsIcon } from "@phosphor-icons/react/Columns";
import { Link } from "@tanstack/react-router";
import type { ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { explorerSearchSchema, type ExplorerSearch } from "./search";

export function Header({
  search,
  children,
}: {
  search: ExplorerSearch;
  children?: ReactNode;
}) {
  return (
    <header className="flex shrink-0 flex-wrap items-center gap-1 border-b px-3 py-2 sm:gap-2 lg:px-6 lg:py-3">
      <Link
        to="/"
        search={explorerSearchSchema.parse({})}
        aria-label="lemauvaiscoin"
        className="mr-auto flex items-center gap-1.5 text-xl font-black tracking-tighter text-brand sm:text-2xl"
      >
        <img
          alt=""
          src="/coin.svg"
          width="36"
          height="36"
          className="size-9 xs:hidden"
        />
        <span className="hidden xs:inline">lemauvaiscoin</span>
      </Link>
      {children}
      <Button asChild size="lg">
        <Link
          id="explorer-comparison"
          to="/"
          search={{ ...search, view: "compare" }}
          aria-label={"Comparer " + search.compare.length + "/4"}
        >
          <ColumnsIcon weight="duotone" />
          <span className="hidden sm:inline">Comparer</span>
          <Badge variant="count">{search.compare.length}</Badge>
        </Link>
      </Button>
    </header>
  );
}
