import {
  getTerritoryProfileOptions,
  listThemesOptions,
} from "@homepedia/api-client/react-query";
import type { ExplorerSearch } from "./search";

export const themesOptions = () => ({
  ...listThemesOptions(),
  staleTime: 600_000,
  retry: false,
});

export function profileOptions(level: ExplorerSearch["level"], code: string) {
  return {
    ...getTerritoryProfileOptions({ path: { level, code } }),
    staleTime: 120_000,
    retry: false,
  };
}

export function dimensions({ theme, property, sale, segment }: ExplorerSearch) {
  if (theme === "sales") return { dwelling_type: property, sale_type: sale };

  if (theme === "energy") return { dwelling_type: property };

  if (theme === "rents") return { segment };

  return {};
}
