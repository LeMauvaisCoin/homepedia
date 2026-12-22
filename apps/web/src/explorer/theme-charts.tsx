import type { ThemeObservation, ThemeSummary } from "@homepedia/api-client";
import { WarningCircleIcon } from "@phosphor-icons/react/WarningCircle";
import {
  Bar,
  BarChart,
  LabelList,
  ReferenceDot,
  type TooltipValueType,
  XAxis,
  YAxis,
} from "recharts";
import { Badge } from "@/components/ui/badge";
import {
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/ui/chart";
import { countFormat } from "./format";
import { formatIndicator } from "./metrics";

type Theme = ThemeSummary["theme"];

type Values = ThemeObservation["values"];

type Distribution = {
  title: string;
  stacked?: boolean;
  series: [code: string, label: string, color?: string][];
};

const distributions: Partial<Record<Theme, Distribution>> = {
  energy: {
    title: "Diagnostics par classe énergétique",
    stacked: true,
    series: [
      ["label_a", "A", "#009c6d"],
      ["label_b", "B", "#52b153"],
      ["label_c", "C", "#78bd76"],
      ["label_d", "D", "#f4e70f"],
      ["label_e", "E", "#f0b50f"],
      ["label_f", "F", "#eb8235"],
      ["label_g", "G", "#d7221f"],
    ],
  },
  housing: {
    title: "Occupation des logements",
    stacked: true,
    series: [
      ["main_residences", "Résidences principales"],
      ["secondary_residences", "Secondaires ou occasionnelles"],
      ["vacant_dwellings", "Vacants"],
    ],
  },
  clay_risk: {
    title: "Exposition des bâtiments au retrait-gonflement des argiles",
    stacked: true,
    series: [
      ["high_exposure_pct", "Forte"],
      ["medium_exposure_pct", "Moyenne"],
      ["low_exposure_pct", "Faible"],
      ["no_exposure_pct", "Nulle"],
    ],
  },
  land_cover: {
    title: "Occupation du sol",
    stacked: true,
    series: [
      ["artificial_ha", "Zones artificialisées"],
      ["agricultural_ha", "Terres agricoles"],
      ["forest_ha", "Forêts et milieux semi-naturels"],
      ["wetland_ha", "Zones humides"],
      ["water_ha", "Eaux"],
    ],
  },
  population: {
    title: "Habitants par tranche d’âge",
    series: [
      ["population_under_15", "Moins de 15 ans"],
      ["population_15_24", "15 à 24 ans"],
      ["population_25_39", "25 à 39 ans"],
      ["population_40_54", "40 à 54 ans"],
      ["population_55_64", "55 à 64 ans"],
      ["population_65_79", "65 à 79 ans"],
      ["population_80_plus", "80 ans et plus"],
    ],
  },
  businesses: {
    title: "Établissements par secteur",
    series: [
      ["industry", "Industrie"],
      ["construction", "Construction"],
      ["trade_transport_hospitality", "Commerce, transports, hôtellerie"],
      ["information_communication", "Information et communication"],
      ["finance_insurance", "Finance et assurance"],
      ["real_estate", "Immobilier"],
      ["business_services", "Services aux entreprises"],
      ["public_education_health", "Administration, éducation, santé"],
      ["other_services", "Autres services"],
    ],
  },
  facilities: {
    title: "Équipements par domaine",
    series: [
      ["services", "Services"],
      ["shops", "Commerces"],
      ["education", "Enseignement"],
      ["health", "Santé"],
      ["transport", "Transports"],
      ["sports_leisure_culture", "Sport, loisirs, culture"],
      ["tourism", "Tourisme"],
    ],
  },
};

const riskFields: Partial<Record<Theme, [string, string][]>> = {
  risks: [
    ["flood_risk", "Inondation"],
    ["ground_movement_risk", "Mouvement de terrain"],
    ["earthquake_risk", "Séisme"],
    ["wildfire_risk", "Feu de forêt"],
    ["industrial_risk", "Risque industriel"],
    ["nuclear_risk", "Risque nucléaire"],
    ["dam_failure_risk", "Rupture de barrage"],
    ["in_flood_atlas", "Atlas des zones inondables"],
  ],
  seismic_tri: [
    ["seismic_label", "Sismicité"],
    ["in_flood_tri", "Territoire à risque important d’inondation"],
  ],
  radon: [["radon_class", "Potentiel radon"]],
  coastline: [
    ["erosion_listed", "Inscription au décret sur le recul du trait de côte"],
  ],
  water: [
    ["bacteriological_failures", "Non-conformités bactériologiques"],
    ["chemical_failures", "Non-conformités physico-chimiques"],
    ["chemical_derogations", "Dérogations physico-chimiques"],
  ],
};

const percent = new Intl.NumberFormat("fr-FR", {
  style: "percent",
  maximumFractionDigits: 1,
});

function formatCount(value: TooltipValueType | undefined) {
  return typeof value === "number"
    ? countFormat.format(Math.round(value))
    : null;
}

function DistributionChart({
  theme,
  distribution,
  values,
}: {
  theme: Theme;
  distribution: Distribution;
  values: Values;
}) {
  const { title, series, stacked } = distribution;

  const data = series.flatMap(([code, label, color], index) => {
    const value = values[code];

    if (typeof value !== "number") return [];

    return [
      {
        code,
        label,
        value,
        amount: formatCount(value),
        color: color ?? `var(--chart-${stacked ? 5 - index : 4})`,
      },
    ];
  });

  if (data.length !== series.length) return null;

  if (stacked) {
    const sum = data.reduce((acc, item) => acc + item.value, 0);

    if (sum <= 0) return null;

    const total = theme === "clay_risk" ? 100 : sum;

    const config = Object.fromEntries(
      data.map(({ code, label, color, value }) => [
        code,
        { color, label: `${label} ${percent.format(value / total)}` },
      ]),
    );

    return (
      <figure className="grid grid-cols-1 gap-2 tabular-nums">
        <figcaption className="text-sm font-medium">{title}</figcaption>
        <ChartContainer
          className={theme === "land_cover" ? "h-52 w-full" : "h-36 w-full"}
          config={config}
        >
          <BarChart
            accessibilityLayer
            aria-label={title}
            layout="vertical"
            stackOffset="expand"
            data={[values]}
          >
            <XAxis type="number" domain={[0, 1]} hide />
            <YAxis type="category" hide />
            <ChartLegend
              itemSorter={null}
              content={<ChartLegendContent className="flex-wrap" />}
            />
            {data.map(({ code, color }) => (
              <Bar
                key={code}
                dataKey={code}
                stackId="total"
                barSize={28}
                fill={color}
                isAnimationActive={false}
              />
            ))}
          </BarChart>
        </ChartContainer>
      </figure>
    );
  }

  return (
    <figure className="grid grid-cols-1 gap-2">
      <figcaption className="text-sm font-medium">{title}</figcaption>
      <ChartContainer
        className={theme === "businesses" ? "h-96 w-full" : "h-64 w-full"}
        config={{ value: { label: title, color: "var(--chart-4)" } }}
      >
        <BarChart
          accessibilityLayer
          aria-label={title}
          data={data}
          layout="vertical"
          margin={{ right: 66 }}
        >
          <XAxis type="number" hide />
          <YAxis
            type="category"
            dataKey="label"
            axisLine={false}
            tickLine={false}
            width={110}
            interval={0}
          />
          <ChartTooltip
            isAnimationActive={false}
            content={<ChartTooltipContent formatter={formatCount} />}
          />
          <Bar
            dataKey="value"
            fill="var(--chart-4)"
            maxBarSize={18}
            radius={[0, 4, 4, 0]}
            isAnimationActive={false}
          >
            <LabelList
              dataKey="amount"
              position="right"
              className="fill-foreground tabular-nums"
            />
          </Bar>
          {data
            .filter((item) => item.value === 0)
            .map((item) => (
              <ReferenceDot
                key={item.code}
                r={0}
                x={0}
                y={item.label}
                label={{
                  value: item.amount,
                  position: "right",
                  className: "fill-foreground tabular-nums",
                }}
              />
            ))}
        </BarChart>
      </ChartContainer>
    </figure>
  );
}

export function ThemeCharts({
  theme,
  observation,
}: {
  theme: Theme;
  observation: ThemeObservation | null | undefined;
}) {
  if (!observation) return null;

  const distribution = distributions[theme];

  if (distribution)
    return (
      <DistributionChart
        theme={theme}
        distribution={distribution}
        values={observation.values}
      />
    );

  const fields = riskFields[theme];

  if (!fields) return null;

  return (
    <dl className="grid gap-2 text-sm">
      {fields.map(([code, label]) => {
        const value = observation.values[code];

        const flagged =
          value === true ||
          (theme === "water" && typeof value === "number" && value > 0);

        return (
          <div className="flex items-center justify-between gap-3" key={code}>
            <dt>{label}</dt>
            <dd>
              <Badge variant={flagged ? "secondary" : "outline"}>
                {flagged && <WarningCircleIcon aria-hidden />}
                {formatIndicator({ code, unit: "" }, value)}
              </Badge>
            </dd>
          </div>
        );
      })}
    </dl>
  );
}
