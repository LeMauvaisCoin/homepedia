import type { ThemeSummary } from "@homepedia/api-client";

export const categoryLabels = {
  market: "Marché immobilier",
  demographics: "Population",
  housing: "Logement",
  economy: "Économie",
  services: "Services et équipements",
  environment_risks: "Environnement et risques",
  territory: "Territoire",
} satisfies Record<ThemeSummary["category"], string>;

export const levels = {
  commune: "Communes",
  departement: "Départements",
  region: "Régions",
  arrondissement: "Arrondissements",
};
