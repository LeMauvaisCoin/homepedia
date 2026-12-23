import type {
  IndicatorDefinition,
  ThemeObservation,
  ThemeSummary,
} from "@homepedia/api-client";
import { countFormat } from "./format";

type Theme = ThemeSummary["theme"];

type Observation = ThemeObservation | undefined | null;

type Value = ThemeObservation["values"][string] | undefined;

const metrics = {
  sales: ["median_price_m2", "Prix médian au m²", "€/m²"],
  rents: ["rent_m2", "Loyer mensuel estimé, charges comprises", "€/m²"],
  income: ["median_living_standard", "Niveau de vie médian", "€/an"],
  population: ["population", "Population", "hab."],
  employment: ["active_15_64", "Actifs de 15 à 64 ans", "hab."],
  housing: ["dwellings", "Nombre de logements", "logements"],
  energy: ["median_primary_energy_m2", "Consommation médiane", "kWh/m²/an"],
  vacancy: ["vacant_dwellings", "Logements privés vacants", "logements"],
  condominiums: ["condominiums", "Copropriétés immatriculées", "copropriétés"],
  construction: ["dwellings", "Logements autorisés", "logements/an"],
  social_housing: ["social_dwellings", "Logements sociaux", "logements"],
  businesses: ["establishments", "Établissements", "étab."],
  business_creations: [
    "business_creations",
    "Créations d’entreprises",
    "créations/an",
  ],
  facilities: ["facilities", "Nombre d’équipements", "équipements"],
  primary_schools: ["mean_ips", "IPS moyen des écoles", ""],
  middle_schools: ["mean_ips", "IPS moyen des collèges", ""],
  high_schools: ["pass_rate", "Réussite au baccalauréat", "%"],
  medical_access: ["apl", "Accès aux généralistes par habitant", "consult./an"],
  fibre: ["fibre_premises", "Locaux raccordables à la fibre", "locaux"],
  crime: ["burglaries", "Cambriolages de logement", "infractions/an"],
  risks: [
    "disaster_orders",
    "Catastrophes naturelles reconnues",
    "reconnaissances",
  ],
  clay_risk: ["high_exposure_pct", "Bâtiments en aléa fort", "%"],
  seismic_tri: ["seismic_zone", "Zone de sismicité", "1 à 5"],
  radon: ["radon_class", "Potentiel radon", "classe de 1 à 3"],
  water: ["samples", "Contrôles de l’eau potable", "prélèvements/an"],
  coastline: [
    "erosion_listed",
    "Inscription au décret sur le recul du trait de côte",
    "",
  ],
  consumption: ["electricity_mwh", "Électricité résidentielle", "MWh/an"],
  land_cover: ["artificial_ha", "Surfaces artificialisées", "ha"],
  addresses: ["addresses", "Nombre d’adresses", "adresses"],
} as const satisfies Record<Theme, readonly [string, string, string]>;

const missing = "Non disponible";

const rateFormat = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 });

const countUnits = new Set(["habitants", "hab.", "logements"]);

function singular(unit: string) {
  if (unit === "locaux") return "local";

  if (unit === "réseaux") return "réseau";

  if (unit === "unités légales") return "unité légale";

  if (unit === "victimes entendues par an") return "victime entendue par an";

  if (unit.startsWith("€") || unit === "mis en cause par an") return unit;

  return unit.replace(/s(?=$|\/an| par an)/u, "");
}

const segmentLabels = new Map([
  ["flat", "Appartement"],
  ["flat_1_2_rooms", "Appartement de 1 ou 2 pièces"],
  ["flat_3_rooms_plus", "Appartement de 3 pièces ou plus"],
  ["house", "Maison"],
]);

export function formatDimensions(
  dimensions: Partial<NonNullable<ThemeObservation["dimensions"]>> | undefined,
) {
  const { dwelling_type, sale_type, segment } = dimensions ?? {};

  return [
    dwelling_type,
    sale_type,
    segment && (segmentLabels.get(segment) ?? segment),
  ]
    .filter(Boolean)
    .join(" · ");
}

export function primaryIndicator(theme: Theme) {
  return metrics[theme][0];
}

export function metricLabel(theme: Theme) {
  return metrics[theme][1];
}

export function metricValue(theme: Theme, observation: Observation) {
  const value = observation?.values[primaryIndicator(theme)];

  return typeof value === "number" ? value : null;
}

export function isLowCount(theme: Theme, observation: Observation) {
  if (!observation) return false;

  if (theme === "sales") return observation.values.q25_price_m2 == null;

  return (
    theme === "energy" && observation.values.median_primary_energy_m2 == null
  );
}

export function formatIndicator(
  { code, unit }: Pick<IndicatorDefinition, "code" | "unit">,
  value: Value,
) {
  if (value == null) return missing;

  if (typeof value === "boolean") return value ? "Oui" : "Non";

  if (typeof value === "string") {
    if (code === "estimated_on" && value === "maille")
      return "Groupe de communes";

    return value.charAt(0).toUpperCase() + value.slice(1);
  }

  if (unit === "année") return String(value);

  if (code === "radon_class") return `Classe ${value} sur 3`;

  if (code === "seismic_zone") return `Zone ${value} sur 5`;

  const displayed = countUnits.has(unit) ? Math.round(value) : value;
  const amount = countFormat.format(displayed);

  if (!unit || unit === "indice") return amount;

  return `${amount} ${displayed === 1 ? singular(unit) : unit}`;
}

export function formatObservation(
  indicator: Pick<IndicatorDefinition, "code" | "unit">,
  observation: Observation,
  compact?: (value: number) => string,
) {
  const { code } = indicator;
  const value = observation?.values[code];
  const formatted = formatIndicator(indicator, value);

  if (typeof value !== "number") return formatted;

  const label = compact && formatted.length > 16 ? compact(value) : formatted;

  const withheld =
    code === "electricity_mwh"
      ? observation?.values.electricity_withheld_cells
      : code === "gas_mwh"
        ? observation?.values.gas_withheld_cells
        : undefined;

  return typeof withheld === "number" && withheld > 0 ? "≥ " + label : label;
}

export function formatMetric(theme: Theme, observation: Observation) {
  const [code, , unit] = metrics[theme];

  return formatObservation({ code, unit }, observation);
}

const offences = [
  ["burglaries", "Cambriolages de logement"],
  ["domestic_violence", "Violences physiques intrafamiliales"],
  ["other_violence", "Violences physiques hors cadre familial"],
  ["sexual_violence", "Violences sexuelles"],
  ["armed_robberies", "Vols avec armes"],
  ["violent_thefts", "Vols violents sans arme"],
  ["thefts", "Vols sans violence contre des personnes"],
  ["vehicle_thefts", "Vols de véhicule"],
  ["thefts_from_vehicles", "Vols dans les véhicules"],
  ["vehicle_accessory_thefts", "Vols d’accessoires sur véhicules"],
  ["vandalism", "Destructions et dégradations volontaires"],
  ["fraud", "Escroqueries et fraudes aux moyens de paiement"],
  ["drug_trafficking", "Trafic de stupéfiants"],
  ["drug_use", "Usage de stupéfiants"],
  ["drug_use_fines", "Amendes pour usage de stupéfiants"],
] as const;

function rate(label: string, count: Value, base: Value, scale = 100) {
  if (typeof count !== "number" || typeof base !== "number" || base <= 0) {
    return { label, value: missing, raw: undefined };
  }

  const result = (count / base) * scale;

  const amount =
    result > 0 && result < 0.01 ? "< 0,01" : rateFormat.format(result);

  return { label, raw: result, value: scale === 100 ? `${amount} %` : amount };
}

export function ratios(theme: Theme, observation: Observation) {
  const v = observation?.values ?? {};

  switch (theme) {
    case "employment":
      return [
        rate(
          "Taux de chômage des actifs de 15 à 64 ans",
          v.unemployed_15_64,
          v.active_15_64,
        ),
        rate(
          "Taux d’activité des 15 à 64 ans",
          v.active_15_64,
          v.population_15_64,
        ),
      ];
    case "housing":
      return [
        rate(
          "Résidences principales parmi les logements",
          v.main_residences,
          v.dwellings,
        ),
        rate(
          "Résidences secondaires et occasionnelles parmi les logements",
          v.secondary_residences,
          v.dwellings,
        ),
        rate("Taux de vacance des logements", v.vacant_dwellings, v.dwellings),
        rate("Maisons parmi les logements", v.houses, v.dwellings),
        rate("Appartements parmi les logements", v.flats, v.dwellings),
        rate(
          "Propriétaires parmi les résidences principales",
          v.owner_occupied,
          v.main_residences,
        ),
        rate(
          "Locataires parmi les résidences principales",
          v.rented,
          v.main_residences,
        ),
        rate(
          "Locations HLM parmi les résidences principales",
          v.social_rented,
          v.main_residences,
        ),
      ];
    case "vacancy":
      return [
        rate(
          "Taux de vacance du parc privé",
          v.vacant_dwellings,
          v.private_dwellings,
        ),
      ];
    case "energy": {
      const poor =
        typeof v.label_f === "number" && typeof v.label_g === "number"
          ? v.label_f + v.label_g
          : null;

      return [rate("Part des diagnostics classés F ou G", poor, v.diagnoses)];
    }

    case "social_housing":
      return [
        rate(
          "Classes E, F ou G parmi les logements sociaux avec DPE",
          v.energy_label_e_f_g,
          v.with_energy_label,
        ),
      ];
    case "fibre":
      return [
        rate(
          "Part des locaux raccordables à la fibre",
          v.fibre_premises,
          v.premises,
        ),
      ];
    case "addresses":
      return [
        rate(
          "Part des adresses certifiées",
          v.certified_addresses,
          v.addresses,
        ),
      ];
    case "crime":
      return offences.map(([code, label]) =>
        code === "burglaries"
          ? rate(`${label} pour 1 000 logements`, v[code], v.dwellings, 1000)
          : rate(`${label} pour 1 000 habitants`, v[code], v.population, 1000),
      );
    default:
      return [];
  }
}
