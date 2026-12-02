import type { SalesObservation } from "@homepedia/api-client";

export function salesStatus(observation: SalesObservation | undefined) {
  if (!observation) return "missing";

  if (observation.sales_count === 0) return "zero";

  return observation.median_price_m2 == null ? "limited" : "published";
}

export const salesStatusLabel = {
  missing: "Données absentes",
  zero: "Aucune vente",
  limited: "Prix au m² non publié",
  published: "Prix au m² publié",
};
