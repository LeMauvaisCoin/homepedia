import type { Territory } from "@homepedia/api-client";
import { listTerritoriesOptions } from "@homepedia/api-client/react-query";
import { queryOptions, type QueryClient } from "@tanstack/react-query";
import { z } from "zod";
import { levelSchema, type ExplorerSearch } from "./search";

type Level = ExplorerSearch["level"];

export interface Suggestion {
  level: Level;
  code: string;
  name: string;
  department?: string;
  detail: string;
  population: number;
  postcode?: string;
}

const GEO_URL = "https://geo.api.gouv.fr/communes";

const GEO_TIMEOUT = 2000;

const CANDIDATES = 20;

const geoSchema = z.array(z.object({ code: z.string() }));

export const isFullCode = (term: string) =>
  /^(?:\d{5}|2[AB]\d{3})$/i.test(term);

const isPostcode = (term: string) => /^\d{5}$/.test(term);

const isCodePrefix = (term: string) => /^(?:\d+|2[AB]\d*)$/i.test(term);

export function normalizeName(name: string) {
  return name
    .normalize("NFD")
    .replaceAll(/\p{M}/gu, "")
    .toLowerCase()
    .replaceAll("œ", "oe")
    .replaceAll(/[^a-z0-9]+/g, " ")
    .replaceAll(/\bst\b/g, "saint")
    .replaceAll(/\bste\b/g, "sainte")
    .trim();
}

function score(item: Suggestion, term: string) {
  if (item.postcode) return 0;

  if (item.code === term.toUpperCase()) return 1;

  if (isCodePrefix(term))
    return item.code.startsWith(term.toUpperCase()) ? 2 : 6;
  const name = normalizeName(item.name);
  const query = normalizeName(term);

  if (name === query) return 2;

  if (name.startsWith(query)) return 3;

  if (name.includes(" " + query)) return 4;

  return name.includes(query) ? 5 : 6;
}

export function rankSuggestions(items: Suggestion[], term: string) {
  return items
    .map((item) => ({ item, rank: score(item, term) }))
    .toSorted(
      (a, b) => a.rank - b.rank || b.item.population - a.item.population,
    )
    .map(({ item }) => item);
}

const territoriesQuery = (level: Level, codes?: string[]) => ({
  ...listTerritoriesOptions({ query: { level, codes, limit: 120 } }),
  staleTime: 600_000,
  retry: false,
});

async function officialCodes(term: string, signal: AbortSignal) {
  if (isCodePrefix(term) && !isPostcode(term)) return [];

  const query = new URLSearchParams({
    fields: "code",
    ...(isPostcode(term)
      ? { codePostal: term, type: "commune-actuelle,arrondissement-municipal" }
      : {
          nom: normalizeName(term),
          boost: "population",
          limit: String(CANDIDATES),
        }),
  });

  const response = await fetch(`${GEO_URL}?${query.toString()}`, {
    signal: AbortSignal.any([signal, AbortSignal.timeout(GEO_TIMEOUT)]),
  });

  if (!response.ok) throw new Error("geo.api.gouv.fr: " + response.status);

  return geoSchema.parse(await response.json()).map((item) => item.code);
}

async function findSuggestions(
  client: QueryClient,
  term: string,
  official: string[],
) {
  const [departments, regions, districts, communes] = await Promise.all([
    client.fetchQuery(territoriesQuery("departement")),
    client.fetchQuery(territoriesQuery("region")),
    client.fetchQuery(territoriesQuery("arrondissement")),
    client.fetchQuery({
      ...listTerritoriesOptions({
        query: {
          level: "commune",
          q: term,
          sort: "population",
          order: "desc",
          limit: CANDIDATES,
        },
      }),
      staleTime: 120_000,
      retry: false,
    }),
  ]);

  const known = new Set(
    [...communes.items, ...districts.items].map((item) => item.code),
  );

  const missing = official.filter((code) => !known.has(code));

  const extra = missing.length
    ? await client.fetchQuery(territoriesQuery("commune", missing))
    : undefined;

  const departmentNames = new Map(
    departments.items.map((item) => [item.code, item.name]),
  );

  const regionNames = new Map(
    regions.items.map((item) => [item.code, item.name]),
  );

  const postcodes = new Set(isPostcode(term) ? official : []);

  function describe(item: Territory) {
    const region = regionNames.get(item.region_code ?? "");
    const department = item.department_code ?? undefined;

    const local =
      item.level === "commune" || item.level === "arrondissement"
        ? department &&
          `${departmentNames.get(department) ?? "Département"} (${department})`
        : undefined;

    return {
      level: levelSchema.parse(item.level),
      code: item.code,
      name: item.name,
      department,
      detail: [local, item.level === "region" ? undefined : region]
        .filter(Boolean)
        .join(" · "),
      population: item.population ?? 0,
      postcode: postcodes.has(item.code) ? term : undefined,
    } satisfies Suggestion;
  }

  const query = normalizeName(term);

  const matches = (item: Territory) =>
    postcodes.has(item.code) ||
    (isCodePrefix(term)
      ? item.code.startsWith(term.toUpperCase())
      : Boolean(query) && normalizeName(item.name).includes(query));

  const items = [
    ...communes.items,
    ...(extra?.items ?? []),
    ...[...departments.items, ...regions.items, ...districts.items].filter(
      matches,
    ),
  ].map(describe);

  return rankSuggestions(items, term);
}

export const suggestionsQuery = (term: string) =>
  queryOptions({
    queryKey: ["territory-suggestions", term],
    queryFn: ({ client }) => findSuggestions(client, term, []),
    staleTime: 120_000,
    retry: false,
  });

export const officialSuggestionsQuery = (term: string) =>
  queryOptions({
    queryKey: ["territory-suggestions", term, "official"],
    queryFn: async ({ client, signal }) =>
      findSuggestions(client, term, await officialCodes(term, signal)),
    staleTime: 600_000,
    retry: 2,
    retryDelay: 0,
  });

export function choicePatch(
  item: Pick<Suggestion, "level" | "code" | "department">,
  search: ExplorerSearch,
  themeLevels: readonly string[] | undefined,
) {
  const choice = {
    q: undefined,
    selected: item.code,
    page: 1,
    ...(search.sort === "metric"
      ? { sort: "population" as const, order: "desc" as const }
      : {}),
  };

  if (item.level === search.level)
    return search.department && search.department !== item.department
      ? { ...choice, department: undefined }
      : choice;

  return {
    ...choice,
    level: item.level,
    department: undefined,
    compare: [],
    period: undefined,
    theme: themeLevels?.includes(item.level) ? search.theme : "sales",
  };
}
