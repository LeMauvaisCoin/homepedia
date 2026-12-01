import { useId, type ComponentProps } from "react";
import { ResponsiveContainer } from "recharts";

type ChartContainerProps = Omit<
  ComponentProps<typeof ResponsiveContainer>,
  "width" | "height"
>;

/** Responsive shadcn/ui chart container with series colors supplied by the app theme. */
export function ChartContainer(props: ChartContainerProps) {
  const titleId = useId();

  return (
    <div data-slot="chart" data-chart={titleId} className="explorer-chart">
      <ResponsiveContainer width="100%" height={256} {...props} />
    </div>
  );
}
