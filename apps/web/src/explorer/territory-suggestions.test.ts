import { expect, test } from "bun:test";
import { explorerSearchSchema } from "./search";
import { addRecent, parseRecent } from "./recent-territories";
import {
  choicePatch,
  normalizeName,
  rankSuggestions,
  type Suggestion,
} from "./territory-suggestions";

function commune(code: string, name: string, population = 0) {
  return {
    level: "commune",
    code,
    name,
    population,
    department: code.slice(0, 2),
    detail: "",
  } satisfies Suggestion;
}

test("ignores accents, hyphens and saint abbreviations in names", () => {
  expect(normalizeName("Saint-Étienne")).toBe(normalizeName("st etienne"));
});

test("ranks exact names first, then the most populated duplicates", () => {
  const items = [
    commune("60223", "Estrées-Saint-Denis", 900_000),
    commune("11339", "Saint-Denis", 523),
    commune("93066", "Saint-Denis", 149_077),
  ];

  expect(
    rankSuggestions(items, "saint denis").map((item) => item.code),
  ).toEqual(["93066", "11339", "60223"]);
});

test("puts a matching postcode before the same INSEE code", () => {
  const items = [
    { ...commune("01004", "A", 9000), postcode: "01500" },
    commune("01500", "B", 90_000),
  ];

  expect(rankSuggestions(items, "01500")[0]?.name).toBe("A");
});

test("drops a department filter that would hide the chosen commune", () => {
  const search = explorerSearchSchema.parse({ department: "69", page: 3 });

  expect(choicePatch(commune("93066", "Saint-Denis"), search, [])).toEqual({
    q: undefined,
    selected: "93066",
    page: 1,
    department: undefined,
  });
  expect(choicePatch(commune("69123", "Lyon"), search, [])).not.toHaveProperty(
    "department",
  );
});

test("switches level and leaves a theme that the level does not support", () => {
  const search = explorerSearchSchema.parse({
    theme: "rents",
    compare: ["69123"],
  });

  const region = { level: "region", code: "53" } as const;

  expect(choicePatch(region, search, ["commune"])).toMatchObject({
    level: "region",
    q: undefined,
    selected: "53",
    compare: [],
    theme: "sales",
  });
  expect(choicePatch(region, search, ["region"])).toMatchObject({
    theme: "rents",
  });
});

test("keeps five distinct recent choices and survives corrupt storage", () => {
  const codes = ["1", "2", "3", "4", "5", "6", "3"];
  let items: Suggestion[] = [];

  for (const code of codes) items = addRecent(items, commune(code, code));

  expect(items.map((item) => item.code)).toEqual(["3", "6", "5", "4", "2"]);
  expect(parseRecent(JSON.stringify(items))).toHaveLength(5);
  expect(parseRecent("{oops")).toEqual([]);
  expect(parseRecent('[{"code":1}]')).toEqual([]);
});
