import { Area, AreaChart, YAxis } from "recharts";
import { ChartContainer } from "@/components/ui/chart";
import type { ThemeObservation } from "@homepedia/api-client";
import { metricValue } from "./metrics";

const config = {
  price: { label: "Prix médian au m²", color: "var(--chart-4)" },
};

interface TrendProps {
  entries: (ThemeObservation | undefined)[];
  muted: boolean;
}

export default function Trend({ entries, muted }: TrendProps) {
  const data = entries.map((item) => ({ price: metricValue("sales", item) }));

  if (data.length < 2 || data.some((item) => item.price == null)) return null;

  const color = muted ? "var(--muted-foreground)" : config.price.color;

  return (
    <div aria-hidden className="hidden w-14 shrink-0 @xs:block">
      <ChartContainer
        className="h-7"
        config={config}
        fixedSize={{ width: 56, height: 28 }}
      >
        <AreaChart
          data={data}
          accessibilityLayer={false}
          margin={{ top: 2, bottom: 2, right: 0, left: 0 }}
        >
          <YAxis hide domain={["dataMin", "dataMax"]} />
          <Area
            dataKey="price"
            type="monotone"
            stroke={color}
            strokeOpacity={muted ? 0.45 : 1}
            fill={color}
            fillOpacity={muted ? 0 : 0.06}
            isAnimationActive={false}
            strokeWidth={muted ? 1.25 : 1.6}
          />
        </AreaChart>
      </ChartContainer>
    </div>
  );
}
