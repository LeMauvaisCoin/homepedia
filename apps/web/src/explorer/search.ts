import { z } from "zod";

const communeCode = z.string().regex(/^(?:[0-9]{5}|2[AB][0-9]{3})$/);

export const explorerSearchSchema = z.object({
  q: z.string().min(1).max(80).optional().catch(undefined),
  department: z
    .string()
    .regex(/^(?:[0-9]{2,3}|2[AB])$/)
    .optional()
    .catch(undefined),
  period: z.number().int().min(1900).max(9999).optional().catch(undefined),
  property: z.enum(["Appartement", "Maison"]).catch("Appartement"),
  sale: z.enum(["Vente", "VEFA"]).catch("Vente"),
  sort: z.enum(["name", "code", "population"]).catch("name"),
  order: z.enum(["asc", "desc"]).catch("asc"),
  page: z.number().int().min(1).max(100_000).catch(1),
  selected: communeCode.optional().catch(undefined),
  compare: z
    .array(communeCode)
    .catch([])
    .transform((codes) => [...new Set(codes)].slice(0, 4)),
  view: z.enum(["explore", "compare"]).catch("explore"),
});

export type ExplorerSearch = z.infer<typeof explorerSearchSchema>;

export function normalizeCommuneQuery(query: string | undefined) {
  return query?.trim() || undefined;
}
