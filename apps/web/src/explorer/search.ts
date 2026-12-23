import { z } from "zod";

export const levelSchema = z.enum([
  "commune",
  "departement",
  "region",
  "arrondissement",
]);

const codesByLevel = {
  commune: /^(?:[0-9]{5}|2[AB][0-9]{3})$/,
  arrondissement: /^[0-9]{5}$/,
  departement: /^(?:[0-9]{2,3}|2[AB])$/,
  region: /^[0-9]{2}$/,
};

const themeSchema = z.enum([
  "sales",
  "rents",
  "income",
  "population",
  "employment",
  "housing",
  "energy",
  "vacancy",
  "condominiums",
  "construction",
  "social_housing",
  "businesses",
  "business_creations",
  "facilities",
  "primary_schools",
  "middle_schools",
  "high_schools",
  "medical_access",
  "fibre",
  "crime",
  "risks",
  "clay_risk",
  "seismic_tri",
  "radon",
  "water",
  "coastline",
  "consumption",
  "land_cover",
  "addresses",
]);

export const segmentSchema = z.enum([
  "flat",
  "flat_1_2_rooms",
  "flat_3_rooms_plus",
  "house",
]);

const codeSchema = z.union([z.string(), z.number().int().transform(String)]);

export const explorerSearchSchema = z
  .object({
    level: levelSchema.catch("commune"),
    theme: themeSchema.catch("sales"),
    segment: segmentSchema.catch("flat"),
    q: codeSchema.pipe(z.string().min(1).max(80)).optional().catch(undefined),
    department: codeSchema
      .pipe(z.string().regex(/^(?:[0-9]{2,3}|2[AB])$/))
      .optional()
      .catch(undefined),
    period: z.number().int().min(1900).max(9999).optional().catch(undefined),
    property: z.enum(["Appartement", "Maison"]).catch("Appartement"),
    sale: z.enum(["Vente", "VEFA"]).catch("Vente"),
    sort: z.enum(["name", "code", "population", "metric"]).catch("population"),
    order: z.enum(["asc", "desc"]).catch("desc"),
    page: z.number().int().min(1).max(100_000).catch(1),
    selected: codeSchema.optional().catch(undefined),
    compare: z.array(codeSchema).catch([]),
    view: z.enum(["explore", "compare"]).catch("explore"),
    chart: z.enum(["snapshot", "history"]).optional().catch(undefined),
    indicator: z
      .string()
      .regex(/^[a-z0-9_]{1,100}$/u)
      .optional()
      .catch(undefined),
  })
  .transform((search) => {
    const valid = (code: string) => codesByLevel[search.level].test(code);

    const department =
      search.level === "commune" ? search.department : undefined;

    const q = search.q;
    const resetSort = search.sort === "metric" && (q || department);

    return {
      ...search,
      q,
      department,
      sort: resetSort ? ("name" as const) : search.sort,
      order: resetSort ? ("asc" as const) : search.order,
      selected:
        search.selected && valid(search.selected) ? search.selected : undefined,
      compare: [...new Set(search.compare.filter(valid))].slice(0, 4),
    };
  });

export type ExplorerSearch = z.infer<typeof explorerSearchSchema>;

export function normalizeCommuneQuery(query: string | undefined) {
  return query?.trim() || undefined;
}

export function toggleComparison(codes: string[], code: string) {
  return codes.includes(code)
    ? codes.filter((item) => item !== code)
    : [...codes, code].slice(0, 4);
}
