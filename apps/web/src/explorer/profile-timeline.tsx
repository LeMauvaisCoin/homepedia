import type { Territory, TerritoryThemeEntry } from "@homepedia/api-client";
import { useId } from "react";
import { Area, AreaChart, CartesianGrid, XAxis, YAxis } from "recharts";
import { Button } from "@/components/ui/button";
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/ui/chart";
import { Skeleton } from "@/components/ui/skeleton";
import { useHistoryQueries } from "./detail-data";
import { formatMetric, metricLabel, metricValue } from "./metrics";
import type { ExplorerSearch } from "./search";

const axisFormat = new Intl.NumberFormat("fr-FR", {
  notation: "compact",
  maximumSignificantDigits: 4,
});

export function ProfileTimeline({
  entry,
  territory,
  search,
}: {
  entry: TerritoryThemeEntry;
  territory: Territory;
  search: ExplorerSearch;
}) {
  const gradient = useId();

  const queries = useHistoryQueries({
    search,
    territories: [territory],
    data: entry,
  });

  if (queries.some((query) => query.isPending))
    return <Skeleton className="h-52" />;
  const failed = queries.filter((query) => query.isError);

  if (failed.length)
    return (
      <Button
        variant="outline"
        onClick={() => failed.forEach((query) => void query.refetch())}
      >
        Recharger l’historique
      </Button>
    );
  const years = entry.publication?.years ?? [];
  const items = queries.flatMap((query) => query.data?.items ?? []);
  const theme = entry.theme;

  const rows = years
    .toSorted((a, b) => a - b)
    .map((year) => {
      const observation = items.find((item) => item.year === year);

      return { year, observation, value: metricValue(theme, observation) };
    });

  if (rows.filter((row) => row.value != null).length < 2)
    return (
      <p className="text-sm text-muted-foreground">
        Historique insuffisant pour tracer une évolution.
      </p>
    );

  const axes = (
    <>
      <CartesianGrid vertical={false} strokeDasharray="4 5" />
      <XAxis
        dataKey="year"
        axisLine={false}
        tickLine={false}
        tickMargin={10}
        minTickGap={10}
      />
      <YAxis
        width={56}
        domain={["auto", "auto"]}
        axisLine={false}
        tickLine={false}
        tickFormatter={(value: number) => axisFormat.format(value)}
        tickCount={5}
      />
      <ChartTooltip
        isAnimationActive={false}
        content={
          <ChartTooltipContent
            formatter={(value) =>
              formatMetric(
                entry.theme,
                rows.find((row) => row.value === value)?.observation,
              )
            }
          />
        }
      />
    </>
  );

  return (
    <ChartContainer
      aria-label={metricLabel(entry.theme) + " par année"}
      className="h-52 w-full"
      config={{
        value: { label: metricLabel(entry.theme), color: "var(--chart-3)" },
      }}
    >
      <AreaChart
        data={rows}
        margin={{ top: 12, right: 18, left: 0, bottom: 3 }}
      >
        <defs>
          <linearGradient id={gradient} x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor="var(--chart-3)" stopOpacity={0.3} />
            <stop
              offset="100%"
              stopColor="var(--chart-3)"
              stopOpacity={0.015}
            />
          </linearGradient>
        </defs>
        {axes}
        <Area
          type="monotone"
          dataKey="value"
          stroke="var(--chart-3)"
          strokeWidth={3}
          fill={"url(#" + gradient + ")"}
          dot={{
            r: 4,
            strokeWidth: 2,
            fill: "var(--background)",
          }}
          activeDot={{ r: 6 }}
          isAnimationActive={false}
        />
      </AreaChart>
    </ChartContainer>
  );
}
