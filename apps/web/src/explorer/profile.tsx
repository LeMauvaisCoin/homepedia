import type {
  TerritoryProfile,
  TerritoryThemeEntry,
} from "@homepedia/api-client";
import { ComparisonBar } from "./comparison-bar";
import { Card, CardContent } from "@/components/ui/card";
import { MapPinIcon } from "@phosphor-icons/react/MapPin";
import { PlusIcon } from "@phosphor-icons/react/Plus";
import { UsersThreeIcon } from "@phosphor-icons/react/UsersThree";
import { XIcon } from "@phosphor-icons/react/X";
import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { Alert, AlertAction, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { profileOptions, themesOptions } from "./api";
import { highlights, observationFor } from "./detail-summary";
import { countFormat } from "./format";
import { formatMetric, ratios } from "./metrics";
import { ProfileIndicators } from "./profile-indicators";
import type { ExplorerSearch } from "./search";
import { lazy, Suspense } from "react";
import { Skyline } from "./skyline";
import { ThemeArrow, ThemeGlyph, ThemePicker } from "./theme-picker";
import { levels } from "./themes";

const City = lazy(() => import("./city"));

interface ProfileProps {
  search: ExplorerSearch;
  code: string;
  onToggle: (code: string) => void;
}

export default function Profile({ search, code, onToggle }: ProfileProps) {
  const query = useQuery(profileOptions(search.level, code));

  const navigate = useNavigate({ from: "/territoires/$level/$code" });
  const profile = query.data;

  function selectSlice({ property, sale, segment, period }: ExplorerSearch) {
    void navigate({
      search: { ...search, property, sale, segment, period },
      replace: true,
      resetScroll: false,
    });
  }

  return (
    <section
      aria-label="Fiche du territoire"
      className={search.compare.length ? "pb-24" : undefined}
    >
      {query.isPending && (
        <Skeleton className="h-64 w-full" aria-label="Chargement de la fiche" />
      )}
      {query.isError && (
        <Alert variant="destructive">
          <AlertTitle>Cette fiche est indisponible.</AlertTitle>
          <AlertAction>
            <Button variant="outline" onClick={() => void query.refetch()}>
              Réessayer
            </Button>
          </AlertAction>
        </Alert>
      )}
      {profile && (
        <Panorama
          profile={profile}
          search={search}
          onSelect={selectSlice}
          onToggle={onToggle}
        />
      )}
      {!!search.compare.length && (
        <div className="pointer-events-none fixed inset-x-2 bottom-4 z-20 flex justify-center *:pointer-events-auto">
          <ComparisonBar
            search={search}
            territories={profile ? [profile.territory] : []}
            onToggle={onToggle}
          />
        </div>
      )}
    </section>
  );
}

interface PanoramaProps {
  profile: TerritoryProfile;
  onToggle: (code: string) => void;
  search: ExplorerSearch;
  onSelect: (search: ExplorerSearch) => void;
}

function Panorama({ profile, search, onSelect, onToggle }: PanoramaProps) {
  const { territory } = profile;
  const selected = search.compare.includes(territory.code);
  const full = !selected && search.compare.length >= 4;
  const catalogue = useQuery(themesOptions());
  const navigate = useNavigate({ from: "/territoires/$level/$code" });
  const entry = profile.themes.find((item) => item.theme === search.theme);

  function supports(theme: TerritoryThemeEntry["theme"]) {
    return (
      catalogue.data?.items
        .find((item) => item.theme === theme)
        ?.levels.includes(search.level) !== false
    );
  }

  function choose(theme: TerritoryThemeEntry["theme"]) {
    void navigate({
      search: {
        ...search,
        theme,
        period: undefined,
        chart: undefined,
        indicator: undefined,
        page: 1,
        sort: search.sort === "metric" ? "population" : search.sort,
      },
      replace: true,
      resetScroll: false,
    });
  }

  const picker = catalogue.isError ? (
    <Button variant="outline" onClick={() => void catalogue.refetch()}>
      Recharger les thèmes
    </Button>
  ) : (
    <ThemePicker
      themes={catalogue.data?.items ?? []}
      search={search}
      choose={choose}
      theme={
        entry ??
        catalogue.data?.items.find((item) => item.theme === search.theme)
      }
    />
  );

  return (
    <div className="grid grid-cols-1 gap-4 sm:gap-5">
      <header className="relative isolate overflow-hidden rounded-3xl bg-atlas-soft ring-1 ring-foreground/10">
        <div className="absolute inset-x-0 bottom-0 -z-10 h-20 sm:left-1/2 sm:h-full">
          {territory.level === "commune" ? (
            <Suspense fallback={<Skyline />}>
              <City code={territory.code} />
            </Suspense>
          ) : (
            <Skyline />
          )}
        </div>
        <div className="grid justify-items-start gap-3 p-5 pb-20 sm:max-w-1/2 sm:py-6 lg:px-8">
          <h1 className="text-3xl font-semibold tracking-tight text-balance wrap-anywhere md:text-4xl lg:text-5xl">
            {territory.name}
          </h1>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-body">
            <span className="inline-flex items-center gap-1.5">
              <MapPinIcon weight="duotone" className="size-4" />
              {levels[search.level].slice(0, -1)} · {territory.code}
            </span>
            {territory.population != null && (
              <span className="inline-flex items-center gap-1.5">
                <UsersThreeIcon weight="duotone" className="size-4" />
                {countFormat.format(territory.population)} habitants
              </span>
            )}
          </div>
          <Button
            variant="outline"
            size="action"
            aria-label={
              selected
                ? "Retirer de la comparaison"
                : full
                  ? "Comparaison complète"
                  : "Ajouter à la comparaison"
            }
            disabled={full}
            onClick={() => onToggle(territory.code)}
          >
            {selected ? <XIcon /> : <PlusIcon />}
            {selected
              ? "Ne plus comparer"
              : full
                ? "Comparaison complète"
                : "Comparer"}
          </Button>
        </div>
      </header>
      <div className="grid grid-cols-1 items-start gap-4 sm:gap-5 lg:grid-cols-3">
        <div className="min-w-0 lg:col-span-2">
          {entry && supports(entry.theme) ? (
            <ProfileIndicators
              key={entry.theme}
              titlePicker={picker}
              entry={entry}
              territory={territory}
              search={search}
              onSelect={onSelect}
            />
          ) : (
            <div className="grid gap-3">
              {picker}
              <p>Ce thème est indisponible pour ce territoire.</p>
            </div>
          )}
        </div>
        <aside>
          <Card>
            <CardContent>
              <h2 className="mb-2 px-2 text-lg font-semibold tracking-tight">
                Autres repères
              </h2>

              <div className="grid">
                {highlights.map(({ theme, label }) => {
                  const other = profile.themes.find(
                    (item) => item.theme === theme,
                  );

                  if (
                    !other ||
                    other.theme === entry?.theme ||
                    !supports(theme)
                  )
                    return null;
                  const observation = observationFor(other, search);

                  const value =
                    theme === "energy" || theme === "fibre"
                      ? ratios(theme, observation)[0]?.value
                      : formatMetric(theme, observation);

                  return (
                    <Button
                      key={theme}
                      variant="territory"
                      size="row"
                      onClick={() => {
                        choose(theme);
                        window.scrollTo({ top: 0, behavior: "instant" });
                      }}
                    >
                      <ThemeGlyph theme={other} />
                      <span className="grid flex-1 gap-1 text-left whitespace-normal">
                        <span className="text-sm text-body">{label}</span>
                        <span className="font-semibold tracking-tight">
                          {observation ? value : "Non disponible"}{" "}
                          {observation && (
                            <span className="ml-1 text-xs font-normal text-muted-foreground">
                              {observation.year}
                            </span>
                          )}
                        </span>
                      </span>
                      <ThemeArrow category={other.category} />
                    </Button>
                  );
                })}
              </div>
            </CardContent>
          </Card>
        </aside>
      </div>
    </div>
  );
}
