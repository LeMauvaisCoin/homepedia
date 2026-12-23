import {
  listTerritoriesOptions,
  listThemeIndicatorsOptions,
} from "@homepedia/api-client/react-query";
import type {
  ThemeSummary,
  ThemeObservation,
  Territory,
} from "@homepedia/api-client";
import { useQueries, useQuery, type QueryClient } from "@tanstack/react-query";
import { useMemo } from "react";
import { dimensions, themesOptions } from "./api";
import { primaryIndicator } from "./metrics";
import { normalizeCommuneQuery, type ExplorerSearch } from "./search";

const cache = { staleTime: 120_000, retry: false };

const empty: Territory[] = [];

function indicators(
  search: ExplorerSearch,
  year: number | undefined,
  limit: number,
  codes?: string[],
  ranked = false,
) {
  return {
    ...listThemeIndicatorsOptions({
      path: { theme: search.theme },
      query: {
        ...dimensions(search),
        level: search.level,
        year,
        limit,
        codes,
        ...(ranked
          ? {
              sort: primaryIndicator(search.theme),
              order: search.order,
              offset: (search.page - 1) * limit,
            }
          : {}),
      },
    }),
    ...cache,
  };
}

const aggregateLimit = 120;

function territoriesOptions(
  search: ExplorerSearch,
  limit: number,
  codes?: string[],
) {
  const { level, department, order, sort, page } = search;

  return {
    ...listTerritoriesOptions({
      query: {
        level,
        q: normalizeCommuneQuery(search.q),
        department_code: department,
        codes,
        sort: sort === "metric" ? "name" : sort,
        order,
        limit,
        offset: codes ? 0 : (page - 1) * limit,
      },
    }),
    ...cache,
  };
}

export async function preloadAggregates(
  client: QueryClient,
  search: ExplorerSearch,
) {
  if (
    search.view !== "explore" ||
    !(search.level === "departement" || search.level === "region") ||
    search.sort === "metric"
  )
    return;
  void client.prefetchQuery(territoriesOptions(search, aggregateLimit));
  await client.prefetchQuery(themesOptions());

  const theme = client
    .getQueryData(themesOptions().queryKey)
    ?.items.find((item) => item.theme === search.theme);

  const year = search.period ?? theme?.publication?.years[0];

  if (
    year &&
    theme?.publication?.years.includes(year) &&
    theme.levels.includes(search.level)
  ) {
    await client.prefetchQuery(indicators(search, year, aggregateLimit));
  }
}

export function useResults(
  search: ExplorerSearch,
  theme: ThemeSummary | undefined,
) {
  const { level, sort } = search;
  const year = search.period ?? theme?.publication?.years[0];
  const all = level === "region" || level === "departement";
  const limit = all ? aggregateLimit : 50;
  const ranked = sort === "metric" && year != null;

  const ranking = useQuery({
    ...indicators(search, year, limit, undefined, true),
    enabled: ranked,
  });

  const rankedCodes = ranked
    ? ranking.data?.items.map((item) => item.code)
    : undefined;

  const list = useQuery({
    ...territoriesOptions(search, limit, rankedCodes),
    enabled: !ranked || Boolean(rankedCodes?.length),
  });

  const pageItems = useMemo(() => {
    const items = list.data?.items ?? empty;

    if (!ranked) return items;
    const byCode = new Map(items.map((item) => [item.code, item]));

    return (
      ranking.data?.items.flatMap((item) => byCode.get(item.code) ?? []) ??
      empty
    );
  }, [list.data, ranked, ranking.data]);

  const selected = search.selected;

  const outsidePage = Boolean(
    selected &&
    !all &&
    !ranked &&
    !search.q &&
    list.isSuccess &&
    !pageItems.some((item) => item.code === selected),
  );

  const extra = useQuery({
    ...listTerritoriesOptions({
      query: {
        level,
        codes: selected ? [selected] : undefined,
        department_code: search.department,
        limit: 1,
      },
    }),
    enabled: outsidePage,
    ...cache,
  });

  const pinned = outsidePage ? extra.data?.items[0] : undefined;

  const territories = useMemo(
    () => (pinned ? [pinned, ...pageItems] : pageItems),
    [pinned, pageItems],
  );

  const codes = all ? undefined : territories.map((item) => item.code);
  const indicatorLimit = Math.max(limit, territories.length);

  const values = useQuery({
    ...indicators(search, year, indicatorLimit, codes),
    enabled: !ranked && year != null && (all || territories.length > 0),
  });

  const current = ranked ? ranking : values;

  const observations = useMemo(
    () => new Map(current.data?.items.map((item) => [item.code, item])),
    [current.data],
  );

  const years =
    theme?.publication?.years
      .filter((item) => year != null && item < year)
      .slice(0, 4)
      .toReversed() ?? [];

  const history = useQueries({
    queries:
      search.theme === "sales" && current.data && territories.length
        ? years.map((item) => indicators(search, item, indicatorLimit, codes))
        : [],
  });

  const past = history.map(
    (result) => new Map(result.data?.items.map((item) => [item.code, item])),
  );

  function series(code: string) {
    const entries: (ThemeObservation | undefined)[] = past.map((items) =>
      items.get(code),
    );

    entries.push(observations.get(code));

    return entries;
  }

  return {
    territories,
    observations,
    series,
    limit,
    year,
    total: ranked ? ranking.data?.total : list.data?.total,
    failed: (ranked && ranking.isError) || list.isError,
    loading: ranked
      ? ranking.isPending || Boolean(rankedCodes?.length && list.isPending)
      : list.isPending,
    missing: !ranked && values.isError,
    pending: year != null && current.isPending,
    retry: () => {
      if (current.isError) void current.refetch();

      if (list.isError) void list.refetch();
    },
  };
}
