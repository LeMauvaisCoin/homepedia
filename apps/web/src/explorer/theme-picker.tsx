import { cn } from "cn";
import { HouseIcon } from "@phosphor-icons/react/House";
import { KeyIcon } from "@phosphor-icons/react/Key";
import { WalletIcon } from "@phosphor-icons/react/Wallet";
import { UsersThreeIcon } from "@phosphor-icons/react/UsersThree";
import { BriefcaseIcon } from "@phosphor-icons/react/Briefcase";
import { BuildingsIcon } from "@phosphor-icons/react/Buildings";
import { LightningIcon } from "@phosphor-icons/react/Lightning";
import { DoorOpenIcon } from "@phosphor-icons/react/DoorOpen";
import { BuildingApartmentIcon } from "@phosphor-icons/react/BuildingApartment";
import { HardHatIcon } from "@phosphor-icons/react/HardHat";
import { HandHeartIcon } from "@phosphor-icons/react/HandHeart";
import { StorefrontIcon } from "@phosphor-icons/react/Storefront";
import { RocketLaunchIcon } from "@phosphor-icons/react/RocketLaunch";
import { HospitalIcon } from "@phosphor-icons/react/Hospital";
import { BackpackIcon } from "@phosphor-icons/react/Backpack";
import { BooksIcon } from "@phosphor-icons/react/Books";
import { GraduationCapIcon } from "@phosphor-icons/react/GraduationCap";
import { StethoscopeIcon } from "@phosphor-icons/react/Stethoscope";
import { WifiHighIcon } from "@phosphor-icons/react/WifiHigh";
import { ShieldCheckIcon } from "@phosphor-icons/react/ShieldCheck";
import { ShieldWarningIcon } from "@phosphor-icons/react/ShieldWarning";
import { MountainsIcon } from "@phosphor-icons/react/Mountains";
import { PulseIcon } from "@phosphor-icons/react/Pulse";
import { RadioactiveIcon } from "@phosphor-icons/react/Radioactive";
import { DropIcon } from "@phosphor-icons/react/Drop";
import { WavesIcon } from "@phosphor-icons/react/Waves";
import { PlugIcon } from "@phosphor-icons/react/Plug";
import { TreeIcon } from "@phosphor-icons/react/Tree";
import { MapPinAreaIcon } from "@phosphor-icons/react/MapPinArea";

import { ArrowRightIcon } from "@phosphor-icons/react/ArrowRight";
import { CaretDownIcon } from "@phosphor-icons/react/CaretDown";
import { SquaresFourIcon } from "@phosphor-icons/react/SquaresFour";
import { useState } from "react";
import type { ThemeSummary } from "@homepedia/api-client";
import {
  Command,
  CommandInput,
  CommandGroup,
  CommandList,
  CommandEmpty,
  CommandItem,
} from "@/components/ui/command";
import {
  Popover,
  PopoverTrigger,
  PopoverContent,
} from "@/components/ui/popover";
import { Button } from "@/components/ui/button";
import { categoryLabels } from "./themes";
import type { ExplorerSearch } from "./search";
import { metricLabel } from "./metrics";

const icons = {
  sales: HouseIcon,
  rents: KeyIcon,
  income: WalletIcon,
  population: UsersThreeIcon,
  employment: BriefcaseIcon,
  housing: BuildingsIcon,
  energy: LightningIcon,
  vacancy: DoorOpenIcon,
  condominiums: BuildingApartmentIcon,
  construction: HardHatIcon,
  social_housing: HandHeartIcon,
  businesses: StorefrontIcon,
  business_creations: RocketLaunchIcon,
  facilities: HospitalIcon,
  primary_schools: BackpackIcon,
  middle_schools: BooksIcon,
  high_schools: GraduationCapIcon,
  medical_access: StethoscopeIcon,
  fibre: WifiHighIcon,
  crime: ShieldCheckIcon,
  risks: ShieldWarningIcon,
  clay_risk: MountainsIcon,
  seismic_tri: PulseIcon,
  radon: RadioactiveIcon,
  water: DropIcon,
  coastline: WavesIcon,
  consumption: PlugIcon,
  land_cover: TreeIcon,
  addresses: MapPinAreaIcon,
} satisfies Record<ThemeSummary["theme"], typeof HouseIcon>;

const tones = {
  market: "bg-atlas-soft text-atlas",
  demographics: "bg-ocean-soft text-ocean",
  housing: "bg-orchid-soft text-orchid",
  economy: "bg-lagoon-soft text-lagoon",
  services: "bg-berry-soft text-berry",
  environment_risks: "bg-caution-soft text-caution",
  territory: "bg-indigo-soft text-indigo-ink",
} satisfies Record<ThemeSummary["category"], string>;

function normalize(text: string) {
  return text
    .toLowerCase()
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .replaceAll("’", "'");
}

function matchTheme(_value: string, query: string, keywords: string[] = []) {
  const searchable = normalize(keywords.join(" "));
  const words = normalize(query).trim().split(/\s+/);

  return words.every((word) => searchable.includes(word)) ? 1 : 0;
}

function shortName(label: string) {
  return label.split(" (")[0];
}

export function ThemeArrow({
  category,
}: {
  category: ThemeSummary["category"];
}) {
  return (
    <span
      aria-hidden="true"
      className={cn(
        "relative isolate -mr-1.5 grid size-8 shrink-0 place-items-center rounded-full",
        tones[category],
        "bg-transparent before:absolute before:inset-0 before:-z-10 before:rounded-full before:bg-background before:shadow-xs before:opacity-0 group-hover/button:before:opacity-100 group-focus-visible/button:before:opacity-100 pointer-action:motion-safe:before:transition-opacity pointer-action:motion-safe:before:duration-100",
      )}
    >
      <ArrowRightIcon
        weight="bold"
        className="text-hint group-hover/button:text-inherit group-focus-visible/button:text-inherit pointer-action:motion-safe:transition-transform pointer-action:motion-safe:duration-150 pointer-action:motion-safe:ease-press motion-safe:-translate-x-0.5 motion-safe:group-hover/button:translate-x-0 motion-safe:group-focus-visible/button:translate-x-0"
      />
    </span>
  );
}

export function ThemeGlyph({
  theme,
}: {
  theme: Pick<ThemeSummary, "theme" | "category">;
}) {
  const Icon = icons[theme.theme];

  return (
    <span
      className={cn(
        "inline-grid size-10 shrink-0 place-items-center rounded-xl",
        tones[theme.category],
      )}
    >
      <Icon weight="duotone" className="size-6" />
    </span>
  );
}

export function ThemePicker({
  themes,
  theme: activeTheme,
  search,
  choose,
}: {
  themes: ThemeSummary[];
  theme?: Pick<ThemeSummary, "theme" | "category" | "label">;
  search: ExplorerSearch;
  choose: (theme: ThemeSummary["theme"]) => void;
}) {
  const [open, setOpen] = useState(false);
  const title = activeTheme ? shortName(activeTheme.label) : "Tous les thèmes";

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <h2 className="-mx-3 min-w-0">
        <PopoverTrigger asChild>
          <Button
            variant="ghost"
            size="action"
            aria-label={"Changer de thème, " + title}
            className="h-auto max-w-full"
          >
            {activeTheme ? (
              <ThemeGlyph theme={activeTheme} />
            ) : (
              <SquaresFourIcon />
            )}
            <span className="grid min-w-0 gap-0.5 py-1.5 text-left">
              <span className="truncate text-xs font-medium text-muted-foreground">
                {activeTheme ? categoryLabels[activeTheme.category] : "Thème"}
              </span>
              <span className="truncate text-base leading-tight font-semibold tracking-tight md:text-lg">
                {title}
              </span>
            </span>
            <CaretDownIcon className="mt-4 text-muted-foreground group-hover/button:text-foreground motion-safe:transition-transform motion-safe:duration-150 motion-safe:ease-out group-aria-expanded/button:rotate-180" />
          </Button>
        </PopoverTrigger>
      </h2>
      <PopoverContent
        variant="themes"
        aria-label="Tous les thèmes"
        collisionPadding={12}
      >
        <Command label="Rechercher un thème" filter={matchTheme} loop>
          <CommandInput placeholder="Rechercher un thème, un indicateur…" />
          <CommandList>
            <CommandEmpty>Aucun thème trouvé.</CommandEmpty>
            {Object.entries(categoryLabels).map(([category, heading]) => (
              <CommandGroup key={category} heading={heading}>
                {themes
                  .filter((theme) => theme.category === category)
                  .map((theme) => {
                    const disabled = !theme.levels.includes(search.level);
                    const year = theme.publication?.years[0];
                    const source = theme.label.match(/\((.+)\)$/)?.[1];

                    return (
                      <CommandItem
                        key={theme.theme}
                        value={theme.theme}
                        keywords={[
                          theme.label,
                          metricLabel(theme.theme),
                          heading,
                          ...theme.indicators.map(
                            (indicator) => indicator.label,
                          ),
                        ]}
                        aria-label={theme.label}
                        aria-current={theme.theme === search.theme}
                        data-checked={theme.theme === search.theme}
                        disabled={disabled}
                        onSelect={() => {
                          choose(theme.theme);
                          setOpen(false);
                        }}
                      >
                        <ThemeGlyph theme={theme} />
                        <span className="flex min-w-0 flex-col gap-0.5">
                          <span className="font-semibold leading-snug text-pretty">
                            {shortName(theme.label)}
                          </span>
                          <span className="truncate text-xs text-body">
                            {disabled
                              ? "Indisponible à ce niveau"
                              : [source, year].filter(Boolean).join(" · ") ||
                                "Aucune publication"}
                          </span>
                        </span>
                      </CommandItem>
                    );
                  })}
              </CommandGroup>
            ))}
          </CommandList>
        </Command>
      </PopoverContent>
    </Popover>
  );
}
