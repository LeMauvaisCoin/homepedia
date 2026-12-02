import {
  compareCommunesOptions,
  getCatalogueOptions,
  listIndicatorsOptions,
  listTerritoriesOptions,
} from "@homepedia/api-client/react-query";
import type { ExplorerSearch } from "./search";

export const PAGE_SIZE = 5;

export function territoriesOptions(
  search: ExplorerSearch,
  q: string | undefined,
) {
  return listTerritoriesOptions({
    query: {
      q,
      level: "commune",
      department_code: search.department,
      sort: search.sort,
      order: search.order,
      limit: PAGE_SIZE,
      offset: (search.page - 1) * PAGE_SIZE,
    },
  });
}

export function indicatorOptions(
  codes: string[],
  period: number | undefined,
  search: ExplorerSearch,
) {
  return listIndicatorsOptions({
    query: {
      codes,
      year: period,
      level: "commune",
      dwelling_type: search.property,
      sale_type: search.sale,
      limit: PAGE_SIZE,
    },
  });
}

export function comparisonOptions(
  search: ExplorerSearch,
  period: number | undefined,
) {
  return compareCommunesOptions({
    query: {
      codes: search.compare,
      year: period,
      dwelling_type: search.property,
      sale_type: search.sale,
    },
  });
}

export const catalogueOptions = { ...getCatalogueOptions(), retry: false };
