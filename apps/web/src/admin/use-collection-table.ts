import type { SortingState } from "@tanstack/react-table";
import { useEffect, useState } from "react";
import type { ServerTableControls } from "@/components/ui/data-table";

export function useCollectionTable<const Key extends string>(
  keys: readonly Key[],
) {
  const [offset, setOffset] = useState(0);
  const [sorting, setSorting] = useState<SortingState>([]);
  const [query, setQuery] = useState("");
  const [q, setQ] = useState("");

  useEffect(() => {
    if (query.trim() === q) return undefined;

    const timer = window.setTimeout(() => {
      setQ(query.trim());
      setOffset(0);
    }, 250);

    return () => window.clearTimeout(timer);
  }, [query, q]);

  const sort = keys.find((key) => key === sorting[0]?.id);
  const order = sorting[0]?.desc ? "desc" : "asc";

  function controls(pending: boolean, failed: boolean) {
    return {
      sorting,
      query,
      pending,
      failed,
      onSortingChange: (update) => {
        setSorting(update);
        setOffset(0);
      },
      onQueryChange: (value) => {
        setQuery(value);

        if (!value) {
          setQ("");
          setOffset(0);
        }
      },
    } satisfies ServerTableControls;
  }

  return {
    offset,
    setOffset,
    controls,
    params: {
      offset,
      sort,
      order: sort ? order : undefined,
      q: q || undefined,
    } as const,
    isDefault: !sort && !q,
  };
}
