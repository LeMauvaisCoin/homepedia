import type {
  TerritoryProfile,
  TerritoryThemeEntry,
} from "@homepedia/api-client";
import { ArrowLeftIcon } from "@phosphor-icons/react/ArrowLeft";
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
import { Skyline } from "./skyline";
import { ThemeArrow, ThemeGlyph, ThemePicker } from "./theme-picker";
import { levels } from "./themes";

interface ProfileProps {
  search: ExplorerSearch;
  code: string;
  onToggle: (code: string) => void;
  onExplore: () => void;
}

export default function Profile({
  search,
  code,
  onToggle,
  onExplore,
}: ProfileProps) {
  const query = useQuery(profileOptions(search.level, code));

  const navigate = useNavigate({ from: "/territoires/$level/$code" });
  const selected = search.compare.includes(code);
  const full = !selected && search.compare.length >= 4;
  const profile = query.data;

  function selectSlice({ property, sale, segment }: ExplorerSearch) {
    void navigate({
      search: { ...search, property, sale, segment },
      replace: true,
      resetScroll: false,
    });
  }

  return (
    <section
      aria-label="Fiche du territoire"
      className="grid grid-cols-1 gap-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Button
          variant="outline"
          size="action"
          aria-label="Retour à la carte"
          onClick={onExplore}
        >
          <ArrowLeftIcon />
          <span className="sm:hidden">Carte</span>
          <span className="hidden sm:inline">Retour à la carte</span>
        </Button>
        {profile && (
          <Button
            variant={selected ? "secondary" : "default"}
            size="action"
            aria-label={
              selected
                ? "Retirer de la comparaison"
                : full
                  ? "Comparaison complète"
                  : "Ajouter à la comparaison"
            }
            disabled={full}
            onClick={() => onToggle(code)}
          >
            {selected ? <XIcon /> : <PlusIcon />}
            <span className="sm:hidden">
              {selected ? "Retirer" : full ? "4 sur 4" : "Comparer"}
            </span>
            <span className="hidden sm:inline">
              {selected
                ? "Retirer de la comparaison"
                : full
                  ? "Comparaison complète"
                  : "Ajouter à la comparaison"}
            </span>
          </Button>
        )}
      </div>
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
        <Panorama profile={profile} search={search} onSelect={selectSlice} />
      )}
    </section>
  );
}

interface PanoramaProps {
  profile: TerritoryProfile;
  search: ExplorerSearch;
  onSelect: (search: ExplorerSearch) => void;
}

function Panorama({ profile, search, onSelect }: PanoramaProps) {
  const { territory } = profile;
  const catalogue = useQuery(themesOptions());
  const navigate = useNavigate({ from: "/territoires/$level/$code" });
  const entry = profile.themes.find((item) => item.theme === search.theme);

  function choose(theme: TerritoryThemeEntry["theme"]) {
    void navigate({
      search: {
        ...search,
        theme,
        period: undefined,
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
      featured="Tous les thèmes"
    />
  );

  return (
    <div className="grid grid-cols-1 gap-6">
      <header className="relative isolate overflow-hidden rounded-3xl bg-atlas-soft ring-1 ring-foreground/10">
        <div className="absolute inset-x-0 bottom-0 -z-10 h-24 sm:h-full sm:pl-52 lg:pl-80">
          <Skyline
            paris={territory.code === "75056" && territory.level === "commune"}
          />
        </div>
        <div className="grid gap-3 p-6 pb-24 sm:max-w-sm sm:py-9 lg:max-w-md lg:px-9">
          <h1 className="text-3xl font-semibold tracking-tight text-balance wrap-anywhere xs:text-4xl sm:text-5xl">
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
        </div>
      </header>
      <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-3">
        <div className="min-w-0 lg:col-span-2">
          <div className="mb-3 lg:hidden">{picker}</div>
          {entry ? (
            <ProfileIndicators
              key={entry.theme}
              entry={entry}
              territory={territory}
              search={search}
              onSelect={onSelect}
            />
          ) : (
            <p>Ce thème est indisponible pour ce territoire.</p>
          )}
        </div>
        <aside className="grid gap-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-xl font-semibold tracking-tight">
              Autres repères
            </h2>
            <div className="hidden lg:block">{picker}</div>
          </div>
          <div className="grid">
            {highlights.map(({ theme, label }) => {
              const other = profile.themes.find((item) => item.theme === theme);

              if (
                !other ||
                other.theme === entry?.theme ||
                catalogue.data?.items
                  .find((item) => item.theme === theme)
                  ?.levels.includes(search.level) === false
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
        </aside>
      </div>
    </div>
  );
}
