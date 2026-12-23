import { lazy, Suspense } from "react";
import type { ThemeSummary } from "@homepedia/api-client";
import { StackIcon } from "@phosphor-icons/react/Stack";
import { SlidersHorizontalIcon } from "@phosphor-icons/react/SlidersHorizontal";
import { ThemePicker } from "./theme-picker";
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
import { Badge } from "@/components/ui/badge";
import { CalendarBlankIcon } from "@phosphor-icons/react/CalendarBlank";
import { ArrowCounterClockwiseIcon } from "@phosphor-icons/react/ArrowCounterClockwise";
import { dimensions } from "./api";
import { formatDimensions } from "./metrics";
import { levels } from "./themes";
import { levelSchema, segmentSchema, type ExplorerSearch } from "./search";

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

const TerritorySearch = lazy(() => import("./territory-search"));

export function SearchBar({ search, theme, update }: FiltersProps) {
  return (
    <div
      id="explorer-search"
      className="relative mr-auto flex min-w-0 flex-1 items-center gap-1.5 md:max-w-xl md:gap-2"
    >
      <Suspense
        fallback={
          <Input
            type="search"
            variant="map"
            disabled
            placeholder="Rechercher…"
          />
        }
      >
        <TerritorySearch search={search} update={update} />
      </Suspense>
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
            chart: undefined,
            indicator: undefined,
            theme: theme?.levels.includes(level) ? search.theme : "sales",
          });
        }}
      >
        <SelectTrigger
          aria-label="Niveau géographique"
          className="max-md:w-14 max-md:justify-center"
        >
          <StackIcon className="shrink-0" weight="duotone" />
          <span className="hidden min-w-0 truncate md:block">
            <SelectValue />
          </span>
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

function Field({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <div className="grid min-w-0 grid-cols-1 gap-1.5">
      <span className="text-xs font-medium text-muted-foreground">{label}</span>
      {children}
    </div>
  );
}

function Period({
  search,
  years = [],
  update,
}: DimensionProps & { years?: number[] }) {
  if (!years.length) return null;

  if (years.length === 1)
    return (
      <Badge variant="secondary">
        <CalendarBlankIcon />
        {years[0]}
      </Badge>
    );

  const period = search.period ?? years[0];

  return (
    <Select
      value={period?.toString() ?? ""}
      onValueChange={(value) =>
        update({ period: Number(value), page: 1, selected: undefined })
      }
    >
      <SelectTrigger aria-label="Année" className="shrink-0">
        <CalendarBlankIcon
          className="hidden text-muted-foreground sm:block"
          weight="duotone"
        />
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        {years.map((year) => (
          <SelectItem value={String(year)} key={year}>
            {year}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

type DimensionProps = Pick<FiltersProps, "search" | "update"> & {
  includeDepartment?: boolean;
};

function FilterFields({ search, update, includeDepartment }: DimensionProps) {
  function filter(patch: Partial<ExplorerSearch>) {
    update({ ...patch, page: 1, selected: undefined });
  }

  return (
    <>
      {includeDepartment && (
        <Field label="Département">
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
        </Field>
      )}
      {(search.theme === "sales" || search.theme === "energy") && (
        <Field label="Type de bien">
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
        </Field>
      )}
      {search.theme === "sales" && (
        <Field label="Type de vente">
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
        </Field>
      )}
      {search.theme === "rents" && (
        <Field label="Logement loué">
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
        </Field>
      )}
    </>
  );
}

type ThemeProps = FiltersProps & { themes: ThemeSummary[] };

function ThemeTitle({ search, theme, themes, update }: ThemeProps) {
  return (
    <ThemePicker
      theme={theme}
      themes={themes}
      search={search}
      choose={(value) => {
        if (value !== search.theme)
          update({
            theme: value,
            period: undefined,
            chart: undefined,
            indicator: undefined,
            page: 1,
            sort: search.sort === "metric" ? "population" : search.sort,
          });
      }}
    />
  );
}

function Reset({ search, update, includeDepartment }: DimensionProps) {
  const disabled =
    (!includeDepartment || !search.department) &&
    (search.theme !== "sales" || search.sale === "Vente") &&
    (!["sales", "energy"].includes(search.theme) ||
      search.property === "Appartement") &&
    (search.theme !== "rents" || search.segment === "flat");

  if (disabled) return null;

  return (
    <Button
      aria-label="Réinitialiser les filtres"
      size="sm"
      variant="ghost"
      onClick={() =>
        update({
          ...(includeDepartment ? { department: undefined } : {}),
          page: 1,
          selected: undefined,
          ...(["sales", "energy"].includes(search.theme)
            ? { property: "Appartement" }
            : {}),
          ...(search.theme === "sales" ? { sale: "Vente" } : {}),
          ...(search.theme === "rents" ? { segment: "flat" } : {}),
        })
      }
    >
      <ArrowCounterClockwiseIcon />
      Réinitialiser
    </Button>
  );
}

export function ComparisonControls(props: ThemeProps) {
  return (
    <div className="flex min-w-0 flex-wrap items-center justify-between gap-2">
      <ThemeTitle {...props} />
      <FilterControls {...props} years={props.theme?.publication?.years} />
    </div>
  );
}

export function FilterControls(props: DimensionProps & { years?: number[] }) {
  return (
    <div className="flex min-w-0 max-w-full items-center gap-2">
      <Period {...props} />
      <DimensionFilters {...props} />
    </div>
  );
}

function DimensionFilters(props: DimensionProps) {
  const { search, includeDepartment } = props;

  const summary = [
    formatDimensions(dimensions(search)),
    includeDepartment && search.department && "Dép. " + search.department,
  ]
    .filter(Boolean)
    .join(" · ");

  if (!includeDepartment && !summary) return null;

  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button
          size="action"
          aria-label="Filtres"
          variant="outline"
          className="min-w-0 max-w-full shrink"
        >
          <SlidersHorizontalIcon weight="duotone" />
          <span className="truncate">{summary || "Filtres"}</span>
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" aria-label="Filtres" collisionPadding={12}>
        <div className="flex min-h-7 items-center justify-between gap-2">
          <PopoverTitle>Filtres</PopoverTitle>
          <Reset {...props} />
        </div>
        <div className="grid grid-cols-1 gap-3">
          <FilterFields {...props} />
        </div>
      </PopoverContent>
    </Popover>
  );
}

export function Toolbar(props: ThemeProps) {
  const { search } = props;

  return (
    <div id="explorer-theme" className="flex shrink-0 flex-col gap-1 px-4 py-2">
      <div className="flex min-w-0 flex-1 items-center justify-between gap-3">
        <ThemeTitle {...props} />
      </div>
      <FilterControls
        {...props}
        years={props.theme?.publication?.years}
        includeDepartment={search.level === "commune"}
      />
    </div>
  );
}
