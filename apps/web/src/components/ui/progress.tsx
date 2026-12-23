import * as React from "react";
import { cn } from "cn";
import { Progress as ProgressPrimitive } from "radix-ui";

function Progress({
  className,
  value,
  ...props
}: React.ComponentProps<typeof ProgressPrimitive.Root>) {
  const offset: React.CSSProperties & { "--progress-offset": string } = {
    "--progress-offset": `${(value ?? 0) - 100}%`,
  };

  return (
    <ProgressPrimitive.Root
      value={value}
      data-slot="progress"
      className={cn(
        "relative flex h-1 w-full items-center overflow-x-hidden rounded-full bg-muted",
        className,
      )}
      {...props}
    >
      <ProgressPrimitive.Indicator
        data-slot="progress-indicator"
        className="size-full flex-1 rounded-full bg-brand translate-x-(--progress-offset)"
        style={offset}
      />
    </ProgressPrimitive.Root>
  );
}

export { Progress };
