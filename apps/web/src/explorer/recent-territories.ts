import { useState } from "react";
import { z } from "zod";
import { levelSchema } from "./search";
import type { Suggestion } from "./territory-suggestions";

const STORAGE_KEY = "homepedia:recent-territories";

const LIMIT = 5;

const recentSchema = z.array(
  z.object({
    level: levelSchema,
    code: z.string(),
    name: z.string(),
    department: z.string().optional(),
    detail: z.string(),
    population: z.number(),
  }),
);

export function parseRecent(stored: string | null) {
  try {
    return recentSchema.parse(JSON.parse(stored ?? "[]")).slice(0, LIMIT);
  } catch {
    return [];
  }
}

export function addRecent(items: Suggestion[], item: Suggestion) {
  return [
    { ...item, postcode: undefined },
    ...items.filter(
      (other) => other.level !== item.level || other.code !== item.code,
    ),
  ].slice(0, LIMIT);
}

function read() {
  try {
    return parseRecent(localStorage.getItem(STORAGE_KEY));
  } catch {
    return [];
  }
}

export function useRecentTerritories() {
  const [items, setItems] = useState(read);

  function save(next: Suggestion[]) {
    setItems(next);

    try {
      if (next.length) localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      else localStorage.removeItem(STORAGE_KEY);
    } catch {
      return;
    }
  }

  return {
    items,
    add: (item: Suggestion) => save(addRecent(items, item)),
    clear: () => save([]),
  };
}
