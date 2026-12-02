import { expect, test } from "bun:test";
import { normalizeCommuneQuery } from "./search";

test("trims surrounding whitespace without changing a commune name or code", () => {
  expect(normalizeCommuneQuery(" Lyon ")).toBe("Lyon");
  expect(normalizeCommuneQuery(" Le Puy-en-Velay ")).toBe("Le Puy-en-Velay");
  expect(normalizeCommuneQuery(" 01053 ")).toBe("01053");
});

test("treats a whitespace-only commune query as an absent filter", () => {
  expect(normalizeCommuneQuery(" \t ")).toBeUndefined();
  expect(normalizeCommuneQuery(undefined)).toBeUndefined();
});
