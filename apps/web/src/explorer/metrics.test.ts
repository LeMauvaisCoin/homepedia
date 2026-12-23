import { markerText, comparisonName } from "./territory-format";
import { expect, test } from "bun:test";
import type { ThemeObservation } from "@homepedia/api-client";
import {
  formatDimensions,
  formatIndicator,
  formatMetric,
  formatObservation,
  isLowCount,
  metricValue,
  primaryIndicator,
  ratios,
} from "./metrics";

function observation(values: ThemeObservation["values"]) {
  return {
    code: "01053",
    level: "commune",
    year: 2025,
    values,
  } satisfies ThemeObservation;
}

test("uses a sortable raw metric and distinguishes zero, missing and boolean observations", () => {
  expect(primaryIndicator("sales")).toBe("median_price_m2");
  expect(
    metricValue("fibre", observation({ premises: 20, fibre_premises: 0 })),
  ).toBe(0);
  expect(formatMetric("facilities", observation({ facilities: 0 }))).toBe(
    "0 équipements",
  );
  expect(formatMetric("sales", undefined)).toBe("Non disponible");
  expect(
    metricValue("income", observation({ median_living_standard: null })),
  ).toBeNull();
  const coastline = observation({ erosion_listed: false });
  expect(metricValue("coastline", coastline)).toBeNull();
  expect(formatMetric("coastline", coastline)).toBe("Non");
});

test("matches low-count status with suppressed quartiles and DPE medians", () => {
  expect(isLowCount("sales", null)).toBeFalse();
  expect(
    isLowCount(
      "sales",
      observation({ q25_price_m2: null, median_price_m2: 1000 }),
    ),
  ).toBeTrue();
  expect(isLowCount("sales", observation({ q25_price_m2: 500 }))).toBeFalse();
  expect(
    isLowCount("energy", observation({ median_primary_energy_m2: null })),
  ).toBeTrue();
  expect(
    isLowCount("energy", observation({ median_primary_energy_m2: 0 })),
  ).toBeFalse();
  expect(isLowCount("income", observation({ poverty_rate: null }))).toBeFalse();
});

test("formats French units, dimensions, geographical estimates and ungrouped years", () => {
  expect(formatMetric("rents", observation({ rent_m2: 12.45 }))).toBe(
    "12,45 €/m²",
  );
  expect(formatMetric("fibre", observation({ fibre_premises: 1 }))).toBe(
    "1 local",
  );
  expect(formatMetric("construction", observation({ dwellings: 1 }))).toBe(
    "1 logement/an",
  );
  expect(
    formatDimensions({ dwelling_type: "Maison", sale_type: "Vente" }),
  ).toBe("Maison · Vente");
  expect(formatDimensions({ segment: "flat_3_rooms_plus" })).toBe(
    "Appartement de 3 pièces ou plus",
  );
  expect(formatDimensions(undefined)).toBe("");
  expect(formatIndicator({ code: "estimated_on", unit: "" }, "maille")).toBe(
    "Groupe de communes",
  );
  expect(formatIndicator({ code: "listed_since", unit: "année" }, 2024)).toBe(
    "2024",
  );
  expect(formatMetric("radon", observation({ radon_class: 3 }))).toBe(
    "Classe 3 sur 3",
  );
});

test("reports a lower bound only when consumption is published and partly withheld", () => {
  const values = { electricity_mwh: 12.5, electricity_withheld_cells: 1 };
  expect(formatMetric("consumption", observation(values))).toBe(
    "≥ 12,5 MWh/an",
  );
  expect(
    formatMetric(
      "consumption",
      observation({ ...values, electricity_mwh: null }),
    ),
  ).toBe("Non disponible");
  expect(
    formatMetric(
      "consumption",
      observation({ ...values, electricity_withheld_cells: 0 }),
    ),
  ).toBe("12,5 MWh/an");
});

test("uses unrounded census estimates and the correct base for each employment rate", () => {
  const values = observation({
    population_15_64: 100,
    active_15_64: 80.4,
    unemployed_15_64: 8.04,
  });

  expect(formatMetric("employment", values)).toBe("80 hab.");
  expect(ratios("employment", values).map(({ value }) => value)).toEqual([
    "10 %",
    "80,4 %",
  ]);
});

test("uses all dwellings for housing categories and main residences for tenure", () => {
  const values = observation({
    dwellings: 100,
    main_residences: 80,
    secondary_residences: 15,
    vacant_dwellings: 5,
    houses: 30,
    flats: 69,
    owner_occupied: 40,
    rented: 36,
    social_rented: 8,
  });

  expect(ratios("housing", values).map(({ value }) => value)).toEqual([
    "80 %",
    "15 %",
    "5 %",
    "30 %",
    "69 %",
    "50 %",
    "45 %",
    "10 %",
  ]);
  expect(ratios("vacancy", values)[0]?.value).toBe("Non disponible");
});

test("uses the diagnosed stock without replacing suppressed labels with zero", () => {
  const values = { diagnoses: 20, label_f: 3, label_g: 0 };
  expect(ratios("energy", observation(values))[0]?.value).toBe("15 %");
  expect(
    ratios("energy", observation({ ...values, label_g: null }))[0]?.value,
  ).toBe("Non disponible");
  expect(
    ratios("energy", observation({ ...values, diagnoses: 0 }))[0]?.value,
  ).toBe("Non disponible");

  const social = observation({
    social_dwellings: 100,
    with_energy_label: 50,
    energy_label_e_f_g: 10,
  });

  expect(ratios("social_housing", social)[0]?.value).toBe("20 %");
});

test("preserves true zeros, nonzero small rates and coverage over the estimated base", () => {
  expect(
    ratios("fibre", observation({ premises: 0, fibre_premises: 0 }))[0]?.value,
  ).toBe("Non disponible");
  expect(
    ratios("fibre", observation({ premises: 100, fibre_premises: 101 }))[0]
      ?.value,
  ).toBe("101 %");
  expect(
    ratios("fibre", observation({ premises: 100, fibre_premises: 0 }))[0]
      ?.value,
  ).toBe("0 %");
  expect(
    ratios(
      "addresses",
      observation({ addresses: 100000, certified_addresses: 1 }),
    )[0]?.value,
  ).toBe("< 0,01 %");
});

test("normalizes burglaries per thousand dwellings and all other offences per thousand residents", () => {
  const values = observation({
    population: 2000,
    dwellings: 500,
    burglaries: 2,
    domestic_violence: 2,
    other_violence: 0,
    sexual_violence: null,
  });

  const rows = ratios("crime", values);
  expect(rows).toHaveLength(15);
  expect(rows[0]?.label).toContain("logements");
  expect(
    rows.slice(1).every(({ label }) => label.includes("habitants")),
  ).toBeTrue();
  expect(rows.slice(0, 4).map(({ value }) => value)).toEqual([
    "4",
    "1",
    "0",
    "Non disponible",
  ]);
  expect(ratios("crime", undefined)).toHaveLength(15);
});

test("qualifies withheld gas totals even when shortened for a chart", () => {
  const gas = { code: "gas_mwh", unit: "MWh/an" };
  const partial = observation({ gas_mwh: 1234567890, gas_withheld_cells: 1 });
  expect(formatObservation(gas, partial)).toStartWith("≥ ");
  expect(formatObservation(gas, partial, () => "1,2 Md")).toBe("≥ 1,2 Md");
  expect(
    formatObservation(
      gas,
      observation({ gas_mwh: 0, electricity_withheld_cells: 1 }),
    ),
  ).toBe("0 MWh/an");
  expect(
    formatObservation(
      gas,
      observation({ gas_mwh: null, gas_withheld_cells: 1 }),
    ),
  ).toBe("Non disponible");
});

test("labels coastal markers even when the flag is false", () => {
  expect(markerText("coastline", observation({ erosion_listed: false }))).toBe(
    "Non",
  );
  expect(markerText("coastline", observation({ erosion_listed: true }))).toBe(
    "Oui",
  );
  expect(markerText("coastline", undefined)).toBe("N.D.");
});

test("disambiguates territories only inside a selection with duplicate names", () => {
  const north = { name: "Saint-Denis", code: "93066" };
  const south = { name: "Saint-Denis", code: "11339" };
  expect(comparisonName(north, [north])).toBe("Saint-Denis");
  expect(comparisonName(south, [north, south])).toBe("Saint-Denis (11339)");
});
