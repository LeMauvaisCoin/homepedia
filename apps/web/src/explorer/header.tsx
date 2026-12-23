import { cn } from "cn";
import type { ThemeSummary } from "@homepedia/api-client";
import { ArrowLeftIcon } from "@phosphor-icons/react/ArrowLeft";
import { Link, useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import { AccountButton } from "@/auth";
import { ExplorerActions } from "@/components/explorer-actions";
import { Button } from "@/components/ui/button";
import { SearchBar } from "./filters";
import { explorerSearchSchema, type ExplorerSearch } from "./search";

interface HeaderProps {
  search: ExplorerSearch;
  theme?: ThemeSummary;
  profile?: boolean;
  onExplore?: () => void;
  update?: (patch: Partial<ExplorerSearch>, replace?: boolean) => void;
  showList?: () => void;
}

function ProfileSearch({
  search,
  theme,
}: Pick<HeaderProps, "search" | "theme">) {
  const navigate = useNavigate();
  const [q, setQuery] = useState<string>();

  function update(patch: Partial<ExplorerSearch>) {
    setQuery(patch.q);
    const nextLevel = patch.level ?? search.level;

    if (!patch.selected) {
      if (nextLevel !== search.level) {
        void navigate({
          to: "/",
          search: explorerSearchSchema.parse({
            ...search,
            ...patch,
            view: "explore",
          }),
        });
      }

      return;
    }

    const changed = nextLevel !== search.level;

    void navigate({
      to: "/territoires/$level/$code",
      params: { level: nextLevel, code: patch.selected },
      search: explorerSearchSchema.parse({
        ...search,
        ...patch,
        level: nextLevel,
        theme:
          theme?.levels.includes(nextLevel) === false ? "sales" : search.theme,
        compare: changed ? [] : search.compare,
        period: changed ? undefined : search.period,
        department:
          changed || "department" in patch ? undefined : search.department,
      }),
    });
  }

  return <SearchBar search={{ ...search, q }} theme={theme} update={update} />;
}

export function Header({
  search,
  theme,
  profile,
  onExplore,
  update,
  showList,
}: HeaderProps) {
  return (
    <header className="relative z-30 flex shrink-0 items-center gap-2 bg-background px-3 py-2 md:gap-4 md:px-5 md:py-3">
      {onExplore && (
        <Button
          variant="ghost"
          size="action"
          className="md:order-1"
          aria-label="Retour à la carte"
          onClick={onExplore}
        >
          <ArrowLeftIcon />
          <span className="hidden lg:inline">Retour à la carte</span>
        </Button>
      )}
      <Link
        to="/"
        search={explorerSearchSchema.parse({})}
        aria-label="lemauvaiscoin"
        className={cn(
          "mr-auto flex shrink-0 items-center text-2xl font-black tracking-tighter text-brand",
          onExplore && "max-md:hidden",
        )}
      >
        <img
          alt=""
          src="/coin.svg"
          width="36"
          height="36"
          className="size-8 md:hidden"
        />
        <span className="hidden md:inline">lemauvaiscoin</span>
      </Link>
      {update ? (
        <SearchBar search={search} theme={theme} update={update} />
      ) : (
        <ProfileSearch
          key={search.level + (search.selected ?? "")}
          search={search}
          theme={theme}
        />
      )}
      <div className="flex items-center gap-1 md:order-2 md:gap-4">
        <AccountButton />
        <ExplorerActions
          search={search}
          profile={profile}
          theme={theme}
          period={search.period ?? theme?.publication?.years[0]}
          showList={showList}
        />
      </div>
    </header>
  );
}
