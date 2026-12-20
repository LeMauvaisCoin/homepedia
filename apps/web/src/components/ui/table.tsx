import * as React from "react";
import { cn } from "cn";

function Table({
  className,
  comparison,
  ...props
}: React.ComponentProps<"table"> & { comparison?: boolean }) {
  const viewport = React.useRef<HTMLDivElement>(null);

  React.useLayoutEffect(() => {
    const container = viewport.current;
    const table = container?.querySelector("table");
    const first = table?.querySelector("th");

    if (!container || !table || !first || !comparison) return undefined;

    function updateEdges() {
      if (!container) return;
      const left = container.scrollLeft;
      const remaining = container.scrollWidth - container.clientWidth - left;

      container.toggleAttribute("data-scrolled", left > 1);
      container.toggleAttribute("data-more", remaining > 1);
    }

    const observer = new ResizeObserver(() => {
      container.style.scrollPaddingLeft = first.offsetWidth + "px";
      updateEdges();
    });

    observer.observe(container);
    observer.observe(table);
    observer.observe(first);
    container.addEventListener("scroll", updateEdges, { passive: true });

    return () => {
      observer.disconnect();
      container.removeEventListener("scroll", updateEdges);
    };
  }, [comparison]);

  return (
    <div
      ref={viewport}
      data-slot="table-container"
      className={cn(
        "relative w-full overflow-x-auto overscroll-x-contain",
        comparison &&
          "snap-x snap-proximity data-more:mask-r-from-[calc(100%_-_1rem)] data-scrolled:[&_th:first-child]:shadow-[4px_0_8px_-6px_var(--foreground)] [&_thead_th:not(:first-child)]:snap-start",
      )}
    >
      <table
        data-slot="table"
        className={cn(
          "w-full caption-bottom text-sm",
          comparison &&
            "max-sm:text-xs max-sm:[&_td]:px-2 max-sm:[&_th]:px-2 max-sm:[&_th:first-child]:pl-0 max-sm:[&_th[scope=row]]:py-2",
          className,
        )}
        {...props}
      />
    </div>
  );
}

function TableHeader({ className, ...props }: React.ComponentProps<"thead">) {
  return (
    <thead
      data-slot="table-header"
      className={cn("[&_tr]:border-b", className)}
      {...props}
    />
  );
}

function TableBody({ className, ...props }: React.ComponentProps<"tbody">) {
  return (
    <tbody
      data-slot="table-body"
      className={cn("[&_tr:last-child]:border-0", className)}
      {...props}
    />
  );
}

function TableFooter({ className, ...props }: React.ComponentProps<"tfoot">) {
  return (
    <tfoot
      data-slot="table-footer"
      className={cn(
        "border-t bg-muted/50 font-medium [&>tr]:last:border-b-0",
        className,
      )}
      {...props}
    />
  );
}

function TableRow({ className, ...props }: React.ComponentProps<"tr">) {
  return (
    <tr
      data-slot="table-row"
      className={cn(
        "border-b has-aria-expanded:bg-muted/50 data-[state=selected]:bg-muted in-[tbody]:[&>:first-child]:rounded-l-lg in-[tbody]:[&>:last-child]:rounded-r-lg in-[tbody]:hover:*:bg-accent in-[tbody]:motion-safe:pointer-action:*:transition-colors in-[tbody]:motion-safe:pointer-action:*:duration-100",
        className,
      )}
      {...props}
    />
  );
}

function TableHead({
  className,
  numeric = false,
  ...props
}: React.ComponentProps<"th"> & { numeric?: boolean }) {
  return (
    <th
      data-slot="table-head"
      className={cn(
        "h-10 px-2 text-left align-middle font-medium whitespace-nowrap text-foreground [&:has([role=checkbox])]:pr-0",
        "first:sticky first:left-0 first:z-10 first:bg-card",
        numeric && "text-right",
        className,
      )}
      {...props}
    />
  );
}

function TableCell({
  className,
  numeric = false,
  ...props
}: React.ComponentProps<"td"> & { numeric?: boolean }) {
  return (
    <td
      data-slot="table-cell"
      className={cn(
        "p-2 align-middle whitespace-nowrap [&:has([role=checkbox])]:pr-0",
        numeric && "text-right tabular-nums",
        className,
      )}
      {...props}
    />
  );
}

function TableCaption({
  className,
  ...props
}: React.ComponentProps<"caption">) {
  return (
    <caption
      data-slot="table-caption"
      className={cn("mt-4 text-sm text-muted-foreground", className)}
      {...props}
    />
  );
}

export {
  Table,
  TableHeader,
  TableBody,
  TableFooter,
  TableHead,
  TableRow,
  TableCell,
  TableCaption,
};
