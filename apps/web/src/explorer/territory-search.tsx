import { ArrowClockwiseIcon } from "@phosphor-icons/react/ArrowClockwise";
import { ClockCounterClockwiseIcon } from "@phosphor-icons/react/ClockCounterClockwise";
import { MagnifyingGlassIcon } from "@phosphor-icons/react/MagnifyingGlass";
import { MapPinIcon } from "@phosphor-icons/react/MapPin";
import { TrashIcon } from "@phosphor-icons/react/Trash";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { cn } from "cn";
import {
  useEffect,
  useId,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { Input } from "@/components/ui/input";
import {
  Popover,
  PopoverAnchor,
  PopoverContent,
} from "@/components/ui/popover";
import { Skeleton } from "@/components/ui/skeleton";
import { themesOptions } from "./api";
import type { ExplorerSearch } from "./search";
import { useRecentTerritories } from "./recent-territories";
import {
  choicePatch,
  isFullCode,
  normalizeName,
  officialSuggestionsQuery,
  suggestionsQuery,
  type Suggestion,
} from "./territory-suggestions";

const levelNames = {
  commune: "Commune",
  arrondissement: "Arrondissement",
  departement: "Département",
  region: "Région",
};

interface Row {
  key: string;
  icon: ReactNode;
  label: string;
  detail?: string;
  code?: string;
  run: () => void;
}

interface Group {
  label: string;
  rows: Row[];
}

function useDebounced(value: string) {
  const [debounced, setDebounced] = useState(value);

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), 150);

    return () => clearTimeout(timer);
  }, [value]);

  return debounced;
}

function Option({
  row,
  id,
  active,
  onActive,
}: {
  row: Row;
  id: string;
  active: boolean;
  onActive: () => void;
}) {
  return (
    <div
      id={id}
      role="option"
      tabIndex={-1}
      aria-selected={active}
      onClick={row.run}
      onPointerMove={(event) => {
        if (event.pointerType === "mouse" && !active) onActive();
      }}
      className={cn(
        "flex min-h-11 cursor-pointer items-center gap-3 rounded-xl px-2.5 py-1.5 select-none active:bg-accent",
        active && "bg-accent",
      )}
    >
      {row.icon}
      <span className="grid min-w-0 flex-1">
        <span className="truncate font-medium">{row.label}</span>
        {row.detail && (
          <span className="truncate text-xs text-muted-foreground">
            {row.detail}
          </span>
        )}
      </span>
      {row.code && (
        <span className="text-xs text-muted-foreground tabular-nums">
          {row.code}
        </span>
      )}
    </div>
  );
}

export default function TerritorySearch({
  search,
  update,
}: {
  search: ExplorerSearch;
  update: (patch: Partial<ExplorerSearch>, replace?: boolean) => void;
}) {
  const id = useId();
  const anchor = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const [highlight, setHighlight] = useState<string>();
  const recent = useRecentTerritories();
  const themes = useQuery(themesOptions());
  const value = search.q ?? "";
  const term = value.trim();
  const debounced = useDebounced(term);
  const searching = term.length >= 2;

  const result = useQuery({
    ...suggestionsQuery(debounced),
    enabled: open && searching && debounced.length >= 2,
    placeholderData: keepPreviousData,
  });

  const official = useQuery({
    ...officialSuggestionsQuery(debounced),
    enabled: open && searching && debounced.length >= 2,
  });

  const settled = debounced === term && !result.isPlaceholderData;
  const failed = searching && settled && result.isError;

  function close() {
    setOpen(false);
    setHighlight(undefined);
  }

  function choose(item: Suggestion) {
    const theme = themes.data?.items.find(
      (entry) => entry.theme === search.theme,
    );

    recent.add(item);

    close();
    update(choicePatch(item, search, theme?.levels));
  }

  function territoryRow(item: Suggestion, icon: ReactNode) {
    return {
      key: `${item.level}-${item.code}`,
      icon,
      label: item.name,
      detail: [
        item.postcode && `CP ${item.postcode}`,
        item.level !== search.level && levelNames[item.level],
        item.detail,
      ]
        .filter(Boolean)
        .join(" · "),
      code: isFullCode(term) ? `INSEE ${item.code}` : item.code,
      run: () => choose(item),
    } satisfies Row;
  }

  function buildGroups() {
    if (failed)
      return [
        {
          label: "La recherche est indisponible.",
          rows: [
            {
              key: "retry",
              icon: <ArrowClockwiseIcon className="size-4 shrink-0" />,
              label: "Réessayer",
              run: () => {
                void result.refetch();
                void official.refetch();
              },
            },
          ],
        },
      ];

    if (searching) {
      const items = official.data ?? result.data ?? [];
      const pin = <MapPinIcon className="size-4 shrink-0 text-hint" />;

      return [
        {
          label: "Suggestions",
          rows: items
            .filter((item) => item.level === search.level)
            .slice(0, 6)
            .map((item) => territoryRow(item, pin)),
        },
        {
          label: "Autres niveaux géographiques",
          rows: items
            .filter((item) => item.level !== search.level)
            .slice(0, 3)
            .map((item) => territoryRow(item, pin)),
        },
        {
          label: "Le service des codes postaux ne répond pas.",
          rows:
            settled && official.isError && !official.isFetching
              ? [
                  {
                    key: "retry-official",
                    icon: <ArrowClockwiseIcon className="size-4 shrink-0" />,
                    label: "Réessayer",
                    run: () => void official.refetch(),
                  },
                ]
              : [],
        },
      ];
    }

    if (term || !recent.items.length) return [];

    return [
      {
        label: "Recherches récentes",
        rows: [
          ...recent.items.map((item) =>
            territoryRow(
              item,
              <ClockCounterClockwiseIcon className="size-4 shrink-0 text-hint" />,
            ),
          ),
          {
            key: "clear",
            icon: <TrashIcon className="size-4 shrink-0 text-hint" />,
            label: "Effacer l’historique",
            run: () => {
              recent.clear();
              setHighlight(undefined);
            },
          },
        ],
      },
    ];
  }

  const available: Group[] = buildGroups();
  const groups = available.filter((group) => group.rows.length);
  const rows = groups.flatMap((group) => group.rows);

  const fallback =
    settled &&
    !failed &&
    isFullCode(term) &&
    !official.isFetching &&
    (official.isSuccess || rows.length === 1)
      ? rows[0]?.key
      : undefined;

  const active = rows.find((row) => row.key === (highlight ?? fallback));

  const loading =
    searching &&
    !failed &&
    (!settled || result.isFetching || official.isFetching);

  const empty = searching
    ? "Aucun territoire trouvé."
    : term
      ? "Saisissez au moins deux caractères."
      : "Cherchez par nom, code INSEE ou code postal.";

  const optionId = (row: Row) => `${id}-${row.key}`;

  function move(step: number) {
    if (!rows.length) return;
    const index = active ? rows.indexOf(active) : step > 0 ? -1 : 0;
    const next = rows[(index + step + rows.length) % rows.length];

    if (!next) return;
    setHighlight(next.key);
    document.getElementById(optionId(next))?.scrollIntoView({
      block: "nearest",
    });
  }

  function onKeyDown(event: KeyboardEvent) {
    if (event.nativeEvent.isComposing) return;

    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();

      if (open) move(event.key === "ArrowDown" ? 1 : -1);
      else setOpen(true);
    } else if (event.key === "Enter" && open) {
      event.preventDefault();

      const first = rows[0];

      if (active) active.run();
      else if (
        settled &&
        first?.code &&
        normalizeName(first.label) === normalizeName(term)
      )
        first.run();
      else close();
    } else if (event.key === "Tab") close();
  }

  return (
    <Popover open={open} onOpenChange={(next) => !next && close()}>
      <PopoverAnchor asChild>
        <div ref={anchor} className="relative flex min-w-0 flex-1 items-center">
          <MagnifyingGlassIcon className="pointer-events-none absolute left-3 size-4.5 text-hint max-xs:hidden" />
          <Input
            type="search"
            variant="map"
            role="combobox"
            aria-label="Rechercher un territoire"
            aria-autocomplete="list"
            aria-expanded={open}
            aria-controls={open ? `${id}-list` : undefined}
            aria-activedescendant={
              open && active ? optionId(active) : undefined
            }
            placeholder="Nom ou code"
            autoComplete="off"
            autoCorrect="off"
            spellCheck={false}
            enterKeyHint="search"
            maxLength={80}
            value={value}
            onClick={() => setOpen(true)}
            onKeyDown={onKeyDown}
            onChange={(event) => {
              const text = event.target.value;

              setHighlight(undefined);
              setOpen(true);
              update(
                { q: text || undefined, page: 1, selected: undefined },
                true,
              );
            }}
          />
        </div>
      </PopoverAnchor>
      <PopoverContent
        align="start"
        collisionPadding={12}
        aria-label="Suggestions de territoires"
        className="sm:w-96"
        onOpenAutoFocus={(event) => event.preventDefault()}
        onCloseAutoFocus={(event) => event.preventDefault()}
        onEscapeKeyDown={(event) => {
          event.preventDefault();
          close();
        }}
        onInteractOutside={(event) => {
          if (
            event.target instanceof Node &&
            anchor.current?.contains(event.target)
          )
            event.preventDefault();
        }}
        onMouseDown={(event) => event.preventDefault()}
      >
        <div
          id={`${id}-list`}
          role="listbox"
          aria-label="Territoires"
          aria-busy={loading}
          className="-mx-2 -my-1 grid gap-2"
        >
          {groups.map((group) => (
            <div key={group.label} role="group" aria-label={group.label}>
              <div
                aria-hidden
                className="px-2.5 py-1 text-xs font-semibold text-muted-foreground"
              >
                {group.label}
              </div>
              {group.rows.map((row) => (
                <Option
                  key={row.key}
                  id={optionId(row)}
                  row={row}
                  active={row === active}
                  onActive={() => setHighlight(row.key)}
                />
              ))}
            </div>
          ))}
        </div>
        {!rows.length &&
          (loading ? (
            <div className="grid gap-2">
              <Skeleton className="h-9" />
              <Skeleton className="h-9" />
              <Skeleton className="h-9" />
            </div>
          ) : (
            <p className="text-muted-foreground">{empty}</p>
          ))}
        <p role="status" className="sr-only">
          {loading
            ? "Recherche en cours"
            : failed
              ? "La recherche est indisponible."
              : rows.length
                ? `${rows.length} choix`
                : empty}
        </p>
      </PopoverContent>
    </Popover>
  );
}
