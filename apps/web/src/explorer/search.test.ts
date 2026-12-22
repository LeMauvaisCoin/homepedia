import { expect, test } from "bun:test";
import { dimensions } from "./api";
import {
  explorerSearchSchema,
  toggleComparison,
  normalizeCommuneQuery,
} from "./search";

test("trims surrounding whitespace without changing a commune name or code", () => {
  expect(normalizeCommuneQuery(" Lyon ")).toBe("Lyon");
  expect(normalizeCommuneQuery(" Le Puy-en-Velay ")).toBe("Le Puy-en-Velay");
  expect(normalizeCommuneQuery(" 01053 ")).toBe("01053");
});

test("treats a whitespace-only commune query as an absent filter", () => {
  expect(normalizeCommuneQuery(" \t ")).toBeUndefined();
  expect(normalizeCommuneQuery(undefined)).toBeUndefined();
});

test("keeps unique codes of the requested level and caps the comparison", () => {
  const selection = explorerSearchSchema.parse({
    level: "departement",
    selected: "2A",
    compare: ["01", "01", "2B", "01053", "971", "69", "75"],
  });

  expect(selection.selected).toBe("2A");
  expect(selection.compare).toEqual(["01", "2B", "971", "69"]);
  expect(toggleComparison(selection.compare, "75")).toEqual(selection.compare);
  expect(toggleComparison(selection.compare, "2B")).toEqual([
    "01",
    "971",
    "69",
  ]);
});

test("avoids a national ranking when search or department filters are active", () => {
  expect(
    explorerSearchSchema.parse({ sort: "metric", department: "01" }).sort,
  ).toBe("name");
  expect(explorerSearchSchema.parse({ sort: "metric", q: "Lyon" }).sort).toBe(
    "name",
  );
  expect(
    explorerSearchSchema.parse({
      sort: "metric",
      order: "desc",
      department: "69",
    }).order,
  ).toBe("asc");
  expect(explorerSearchSchema.parse({ sort: "metric" }).sort).toBe("metric");
});

test("only sends dimensions declared by each theme", () => {
  const search = explorerSearchSchema.parse({
    property: "Maison",
    sale: "VEFA",
    segment: "house",
  });

  expect(dimensions(search)).toEqual({
    dwelling_type: "Maison",
    sale_type: "VEFA",
  });
  expect(dimensions({ ...search, theme: "energy" })).toEqual({
    dwelling_type: "Maison",
  });
  expect(dimensions({ ...search, theme: "rents" })).toEqual({
    segment: "house",
  });
  expect(dimensions({ ...search, theme: "facilities" })).toEqual({});
});
