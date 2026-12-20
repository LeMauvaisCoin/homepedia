import type { ThemeSummary } from "@homepedia/api-client";
import { MagnifyingGlassIcon } from "@phosphor-icons/react/MagnifyingGlass";
import { StackIcon } from "@phosphor-icons/react/Stack";
import { SlidersHorizontalIcon } from "@phosphor-icons/react/SlidersHorizontal";
import { ThemePicker } from "./theme-picker";
import { MapTrifoldIcon } from "@phosphor-icons/react/MapTrifold";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Popover,
  PopoverTrigger,
  PopoverContent,
  PopoverTitle,
} from "@/components/ui/popover";
import {
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectItem,
} from "@/components/ui/select";
import { Toggle } from "@/components/ui/toggle";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { levels } from "./themes";
import {
  levelSchema,
  themeSchema,
  segmentSchema,
  type ExplorerSearch,
} from "./search";
import { HouseIcon } from "@phosphor-icons/react/House";
import { KeyIcon } from "@phosphor-icons/react/Key";
import { LightningIcon } from "@phosphor-icons/react/Lightning";
import { ShieldWarningIcon } from "@phosphor-icons/react/ShieldWarning";
import { WalletIcon } from "@phosphor-icons/react/Wallet";
import { WifiHighIcon } from "@phosphor-icons/react/WifiHigh";

const topics = [
  ["sales", "Prix de vente", HouseIcon],
  ["rents", "Loyers", KeyIcon],
  ["income", "Revenus", WalletIcon],
  ["energy", "DPE", LightningIcon],
  ["fibre", "Fibre", WifiHighIcon],
  ["risks", "Risques", ShieldWarningIcon],
] as const;

const departmentCodes = [
  ...Array.from({ length: 95 }, (_, index) =>
    String(index + 1).padStart(2, "0"),
  ).filter((code) => code !== "20"),
  "2A",
  "2B",
  "971",
  "972",
  "973",
  "974",
  "976",
].toSorted();

interface FiltersProps {
  search: ExplorerSearch;
  theme?: ThemeSummary;
  update: (patch: Partial<ExplorerSearch>, replace?: boolean) => void;
}

export function SearchBar({ search, theme, update }: FiltersProps) {
  return (
    <div
      id="explorer-search"
      className="relative order-last flex w-full items-center gap-2 pt-1 lg:order-0 lg:mr-auto lg:max-w-md lg:pt-0 xl:max-w-lg"
    >
      <MagnifyingGlassIcon className="pointer-events-none absolute left-3 size-4.5 text-hint max-xs:hidden" />
      <Input
        type="search"
        variant="map"
        value={search.q ?? ""}
        maxLength={80}
        aria-label="Rechercher un territoire"
        placeholder="Nom ou code INSEE"
        onChange={(event) =>
          update(
            {
              q: event.target.value || undefined,
              page: 1,
              selected: undefined,
            },
            true,
          )
        }
      />
      <Select
        value={search.level}
        onValueChange={(value) => {
          const level = levelSchema.parse(value);

          if (level === search.level) return;
          update({
            level,
            page: 1,
            selected: undefined,
            department: undefined,
            q: undefined,
            compare: [],
            period: undefined,
            theme: theme?.levels.includes(level) ? search.theme : "sales",
          });
        }}
      >
        <SelectTrigger aria-label="Niveau géographique">
          <StackIcon className="hidden sm:block" weight="duotone" />
          <SelectValue />
        </SelectTrigger>
        <SelectContent align="end">
          {Object.entries(levels).map(([id, label]) => (
            <SelectItem key={id} value={id}>
              {label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}

function Filters({ search, theme, update }: FiltersProps) {
  const years = theme?.publication?.years ?? [];
  const period = search.period ?? years[0];

  function filter(patch: Partial<ExplorerSearch>) {
    update({ ...patch, page: 1, selected: undefined });
  }

  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button variant="ghost" size="lg" aria-label="Filtres">
          <SlidersHorizontalIcon className="size-5" weight="duotone" />
          <span className="hidden xs:inline lg:hidden xl:inline">Filtres</span>
          {search.department && <span>{search.department}</span>}
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" collisionPadding={12}>
        <PopoverTitle>Filtres</PopoverTitle>
        {search.level === "commune" && search.view === "explore" && (
          <>
            Département
            <Select
              value={search.department ?? "all"}
              onValueChange={(value) =>
                filter({ department: value === "all" ? undefined : value })
              }
            >
              <SelectTrigger aria-label="Département" className="w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Tous</SelectItem>
                {departmentCodes.map((code) => (
                  <SelectItem value={code} key={code}>
                    {code}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </>
        )}
        Année
        <Select
          value={period?.toString() ?? ""}
          disabled={!years.length}
          onValueChange={(value) => filter({ period: Number(value) })}
        >
          <SelectTrigger aria-label="Année" className="w-full">
            <SelectValue placeholder="Aucune année publiée" />
          </SelectTrigger>
          <SelectContent>
            {years.map((year) => (
              <SelectItem value={String(year)} key={year}>
                {year}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        {(search.theme === "sales" || search.theme === "energy") && (
          <>
            Type de bien
            <Select
              value={search.property}
              onValueChange={(value) =>
                filter({
                  property: value === "Maison" ? "Maison" : "Appartement",
                })
              }
            >
              <SelectTrigger aria-label="Type de bien" className="w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="Appartement">Appartement</SelectItem>
                <SelectItem value="Maison">Maison</SelectItem>
              </SelectContent>
            </Select>
          </>
        )}
        {search.theme === "sales" && (
          <>
            Type de vente
            <Select
              value={search.sale}
              onValueChange={(value) =>
                filter({ sale: value === "VEFA" ? "VEFA" : "Vente" })
              }
            >
              <SelectTrigger aria-label="Type de vente" className="w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="Vente">Vente</SelectItem>
                <SelectItem value="VEFA">VEFA</SelectItem>
              </SelectContent>
            </Select>
          </>
        )}
        {search.theme === "rents" && (
          <>
            Logement loué
            <Select
              value={search.segment}
              onValueChange={(value) =>
                filter({ segment: segmentSchema.parse(value) })
              }
            >
              <SelectTrigger aria-label="Logement loué" className="w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="flat">Appartement</SelectItem>
                <SelectItem value="flat_1_2_rooms">
                  Appartement de 1 ou 2 pièces
                </SelectItem>
                <SelectItem value="flat_3_rooms_plus">
                  Appartement de 3 pièces ou plus
                </SelectItem>
                <SelectItem value="house">Maison</SelectItem>
              </SelectContent>
            </Select>
          </>
        )}
        <Button
          variant="secondary"
          onClick={() =>
            filter({
              period: undefined,
              department: undefined,
              sale: "Vente",
              property: "Appartement",
              segment: "flat",
            })
          }
        >
          Réinitialiser les filtres
        </Button>
      </PopoverContent>
    </Popover>
  );
}

export function Toolbar({
  themes,
  full,
  onFull,
  ...props
}: FiltersProps & {
  themes: ThemeSummary[];
  full: boolean;
  onFull: (full: boolean) => void;
}) {
  const { search, update } = props;

  function choose(value: string) {
    if (value && value !== search.theme)
      update({
        theme: themeSchema.parse(value),
        period: undefined,
        page: 1,
        sort: search.sort === "metric" ? "population" : search.sort,
      });
  }

  const featured = topics.find(([key]) => key === search.theme)?.[1];

  return (
    <div className="flex shrink-0 items-center gap-1 border-b px-2 py-2 sm:px-5">
      <div className="hidden min-w-0 overflow-x-auto scrollbar-none lg:block">
        <ToggleGroup
          spacing={1}
          variant="topic"
          size="lg"
          type="single"
          aria-label="Thèmes principaux"
          value={search.theme}
          onValueChange={choose}
        >
          {topics.map(([key, label, Icon]) => (
            <ToggleGroupItem
              disabled={
                themes
                  .find((t) => t.theme === key)
                  ?.levels.includes(search.level) === false
              }
              key={key}
              value={key}
            >
              <Icon
                weight={search.theme === key ? "fill" : "duotone"}
                className="size-5"
              />
              {label}
            </ToggleGroupItem>
          ))}
        </ToggleGroup>
      </div>
      <ThemePicker
        themes={themes}
        search={search}
        choose={choose}
        featured={featured}
      />
      <div className="ml-auto flex items-center">
        <Filters {...props} />
        {search.view === "explore" && (
          <Toggle
            size="lg"
            aria-label="Carte seule"
            pressed={full}
            onPressedChange={onFull}
          >
            <MapTrifoldIcon weight="duotone" className="size-5" />
            <span className="hidden xl:inline">Carte seule</span>
          </Toggle>
        )}
      </div>
    </div>
  );
}
