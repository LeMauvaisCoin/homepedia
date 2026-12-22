import type {
  IndicatorDefinition,
  ThemeComparison,
} from "@homepedia/api-client";
import { ChartLineIcon } from "@phosphor-icons/react/ChartLine";
import { ChartBarIcon } from "@phosphor-icons/react/ChartBar";
import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  ReferenceDot,
  type LabelProps,
  XAxis,
  YAxis,
} from "recharts";
import { Card, CardContent } from "@/components/ui/card";
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/ui/chart";
import {
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectItem,
} from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  formatAxis,
  historyColors,
  HistoryData,
  useHistoryQueries,
  IndicatorTable,
} from "./detail-data";
import type { ExplorerSearch } from "./search";
import { comparisonName } from "./territory-format";
import { formatObservation, primaryIndicator } from "./metrics";

function BarValue({
  viewBox,
  value,
  horizontal,
  chartWidth,
}: LabelProps & { horizontal: boolean; chartWidth: number }) {
  if (!viewBox || !("x" in viewBox)) return null;
  const { x, y, width, height } = viewBox;

  return (
    <text
      x={horizontal ? chartWidth - 3 : x + width / 2}
      y={horizontal ? y + height / 2 : y - 11}
      dominantBaseline={horizontal ? "central" : "auto"}
      fill="var(--foreground)"
      textAnchor={horizontal ? "end" : "middle"}
      fontWeight={600}
    >
      {value}
    </text>
  );
}

interface BarsProps {
  data: ThemeComparison;
  indicator: IndicatorDefinition;
}

function Bars({ data, indicator }: BarsProps) {
  const [width, setWidth] = useState(0);

  return (
    <ChartContainer
      className="h-60 w-full"
      config={{ value: { label: indicator.label, color: historyColors[0] } }}
      onChartResize={setWidth}
    >
      {width > 0 && <BarPlot data={data} indicator={indicator} width={width} />}
    </ChartContainer>
  );
}

function BarPlot({ data, indicator, width }: BarsProps & { width: number }) {
  const territories = data.items.map((item) => item.territory);

  const rows = data.items.map(({ territory, observation }, index) => {
    const value = observation?.values[indicator.code] ?? null;
    const numeric = typeof value === "number" ? value : null;

    return {
      name: comparisonName(territory, territories),
      code: territory.code,
      value: numeric,
      label:
        numeric === null
          ? "n.d."
          : formatObservation(indicator, observation, formatAxis),
      fullLabel: formatObservation(indicator, observation),
      fill: historyColors[index],
    };
  });

  const horizontal =
    width < 600 ||
    rows.some((row) => row.name.length * 7 > width / rows.length - 20);

  const room = Math.min(94, Math.round(width * 0.28));
  const hasValues = rows.some((row) => row.value !== null);

  const valuesWidth = Math.min(
    126,
    Math.max(50, ...rows.map(({ label }) => label.length * 7 + 9)),
  );

  const limit = Math.max(5, Math.floor(room / 7) - 2);

  function short(name: string) {
    if (name.length <= limit) return name;
    const row = rows.find((item) => item.name === name);

    return row && name.endsWith("(" + row.code + ")")
      ? row.code
      : name.slice(0, limit) + "…";
  }

  return (
    <BarChart
      accessibilityLayer
      data={rows}
      layout={horizontal ? "vertical" : "horizontal"}
      margin={
        horizontal
          ? { right: valuesWidth, left: 0, top: 0, bottom: 0 }
          : { top: 26, right: 20, left: 0, bottom: 0 }
      }
    >
      <CartesianGrid
        vertical={horizontal && hasValues}
        horizontal={!horizontal && hasValues}
        strokeDasharray="3 4"
      />
      {horizontal ? (
        <XAxis type="number" hide />
      ) : (
        <XAxis
          dataKey="name"
          interval={0}
          tickLine={false}
          axisLine={false}
          tickMargin={10}
        />
      )}
      {horizontal ? (
        <YAxis
          type="category"
          dataKey="name"
          tickFormatter={short}
          width={room}
          axisLine={false}
          tickLine={false}
          interval={0}
        />
      ) : (
        <YAxis
          hide={!hasValues}
          width={52}
          tickFormatter={formatAxis}
          tickLine={false}
          axisLine={false}
        />
      )}
      <ChartTooltip
        isAnimationActive={false}
        content={
          <ChartTooltipContent
            formatter={(_value, _name, item) =>
              rows.find((row) => row === item.payload)?.fullLabel
            }
          />
        }
      />
      <Bar
        dataKey="value"
        maxBarSize={horizontal ? 24 : 82}
        radius={horizontal ? [0, 6, 6, 0] : [7, 7, 0, 0]}
        isAnimationActive={false}
      >
        <LabelList
          dataKey={(row: (typeof rows)[number]) =>
            row.value ? row.label : undefined
          }
          content={<BarValue horizontal={horizontal} chartWidth={width} />}
        />
      </Bar>
      {rows
        .filter((row) => !row.value)
        .map((row) => (
          <ReferenceDot
            key={row.code}
            ifOverflow="extendDomain"
            r={0}
            x={horizontal ? 0 : row.name}
            y={horizontal ? row.name : 0}
            label={{
              value: row.label,
              content: <BarValue horizontal={horizontal} chartWidth={width} />,
            }}
          />
        ))}
    </BarChart>
  );
}

export function ComparisonChart({
  result,
  search,
  update,
}: {
  result: ThemeComparison;
  search: ExplorerSearch;
  update: (patch: Partial<ExplorerSearch>) => void;
}) {
  const years = result.publication?.years ?? [];
  const history = years.length > 1;

  const tab = history && search.chart === "history" ? "history" : "snapshot";
  const territories = result.items.map((item) => item.territory);

  const historyQueries = useHistoryQueries({
    search,
    territories: tab === "history" ? territories : [],
    data: result,
  });

  const observations =
    tab === "history"
      ? historyQueries.flatMap((query) => query.data?.items ?? [])
      : result.items.map((item) => item.observation);

  const options = result.indicators.filter(
    ({ code }) =>
      code === search.indicator ||
      observations.some(
        (observation) => typeof observation?.values[code] === "number",
      ),
  );

  const indicator =
    options.find(({ code }) => code === search.indicator) ??
    options.find(({ code }) => code === primaryIndicator(result.theme)) ??
    options[0];

  const selector = indicator ? (
    <div className="flex min-w-0 max-w-full flex-wrap items-center gap-2">
      <span className="text-sm font-medium text-muted-foreground">
        Indicateur
        {indicator.unit &&
          !indicator.label
            .toLowerCase()
            .includes(indicator.unit.toLowerCase()) &&
          " (" + indicator.unit + ")"}
      </span>
      <Select
        value={indicator.code}
        onValueChange={(code) => update({ indicator: code })}
      >
        <SelectTrigger
          className="max-w-full"
          aria-label="Indicateur du graphique"
        >
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {options.map((item) => (
            <SelectItem key={item.code} value={item.code}>
              {item.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  ) : (
    <span className="text-sm font-medium">Données de la publication</span>
  );

  const details = <IndicatorTable data={result} columns={result.items} />;

  const bars = indicator ? (
    <Bars data={result} indicator={indicator} />
  ) : (
    <p className="text-sm text-muted-foreground">
      Aucune valeur à afficher pour cette sélection.
    </p>
  );

  return (
    <Card>
      <CardContent>
        <Tabs
          value={tab}
          onValueChange={(value) =>
            update({ chart: value === "history" ? "history" : undefined })
          }
        >
          <div className="mb-3 flex flex-col-reverse items-start justify-between gap-3 sm:flex-row sm:flex-wrap sm:items-center">
            {selector}
            {history && (
              <TabsList aria-label="Période du graphique">
                <TabsTrigger value="snapshot">
                  <ChartBarIcon />
                  Comparaison
                </TabsTrigger>
                <TabsTrigger value="history">
                  <ChartLineIcon />
                  Historique
                </TabsTrigger>
              </TabsList>
            )}
          </div>
          <TabsContent value="snapshot">
            <div className="grid grid-cols-1 gap-4">
              {bars}
              {details}
            </div>
          </TabsContent>
          {history && (
            <TabsContent value="history">
              <HistoryData
                data={result}
                territories={territories}
                search={search}
                selected={indicator}
              />
            </TabsContent>
          )}
        </Tabs>
      </CardContent>
    </Card>
  );
}
