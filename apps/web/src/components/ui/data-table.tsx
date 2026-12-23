import { ArrowDownIcon } from "@phosphor-icons/react/ArrowDown";
import { ArrowUpIcon } from "@phosphor-icons/react/ArrowUp";
import { ArrowsDownUpIcon } from "@phosphor-icons/react/ArrowsDownUp";
import { ArrowCounterClockwiseIcon } from "@phosphor-icons/react/ArrowCounterClockwise";
import { MagnifyingGlassIcon } from "@phosphor-icons/react/MagnifyingGlass";
import {
  type ColumnDef,
  type OnChangeFn,
  type SortingState,
  columnFilteringFeature,
  createFilteredRowModel,
  createSortedRowModel,
  rowSortingFeature,
  createColumnHelper,
  type RowData,
  tableFeatures,
  useTable,
} from "@tanstack/react-table";
import { cn } from "cn";
import { useRef } from "react";
import { Button } from "@/components/ui/button";
import {
  InputGroup,
  InputGroupInput,
  InputGroupAddon,
} from "@/components/ui/input-group";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

interface DataTableColumnMeta {
  numeric?: boolean;
  rowHeader?: boolean;
}

const columnMeta: DataTableColumnMeta = {};

const features = tableFeatures({
  columnMeta,
  columnFilteringFeature,
  rowSortingFeature,
  filteredRowModel: createFilteredRowModel(),
  sortedRowModel: createSortedRowModel(),
});

const collator = new Intl.Collator("fr", {
  numeric: true,
  sensitivity: "base",
});

type SortValue = string | number | boolean;

function compareValues(a: SortValue, b: SortValue) {
  if (typeof a === "number" && typeof b === "number") return a - b;

  if (typeof a === "number") return -1;

  if (typeof b === "number") return 1;

  return collator.compare(String(a), String(b));
}

function normalize(value: string) {
  return value
    .trim()
    .toLowerCase()
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .replaceAll("’", "'");
}

export interface ServerTableControls {
  sorting: SortingState;
  onSortingChange: OnChangeFn<SortingState>;
  query: string;
  onQueryChange: (value: string) => void;
  pending: boolean;
  failed: boolean;
}

export function dataTableColumns<TData extends RowData>() {
  return createColumnHelper<typeof features, TData>();
}

interface DataTableProps<TData extends RowData> {
  "aria-label": string;
  data: readonly TData[];
  columns: ColumnDef<typeof features, TData>[];
  getRowId: (row: TData) => string;
  comparison?: boolean;
  emptyMessage?: string;
  filterPlaceholder: string;
  server?: ServerTableControls;
}

export function DataTable<TData extends RowData>({
  "aria-label": label,
  data,
  columns,
  getRowId,
  comparison,
  emptyMessage = "Aucun résultat.",
  filterPlaceholder,
  server,
}: DataTableProps<TData>) {
  const search = useRef<HTMLInputElement>(null);

  const table = useTable({
    features,
    columns,
    data,
    getRowId,
    enableMultiSort: false,
    sortDescFirst: false,
    defaultColumn: {
      sortUndefined: "last",
      sortFn: (a, b, id) => compareValues(a.getValue(id), b.getValue(id)),
      filterFn: (row, id, query: string) =>
        normalize(row.getValue<string>(id)).includes(normalize(query)),
    },
    ...(server && {
      manualSorting: true,
      manualFiltering: true,
      state: { sorting: server.sorting },
      onSortingChange: server.onSortingChange,
    }),
  });

  const primary = table.getAllLeafColumns()[0];
  const filter = primary?.getFilterValue();
  const query = server?.query ?? (typeof filter === "string" ? filter : "");

  const changeQuery =
    server?.onQueryChange ??
    ((value: string) => primary?.setFilterValue(value));

  const active = query.length > 0 || table.state.sorting.length > 0;

  const { rows } = table.getRowModel();

  return (
    <div className="grid min-w-0 grid-cols-1 gap-2">
      <div className="flex items-center gap-2">
        <InputGroup className="h-10 max-w-xs rounded-xl bg-paper focus-within:bg-background">
          <InputGroupInput
            ref={search}
            type="search"
            aria-label={filterPlaceholder}
            placeholder={filterPlaceholder + "…"}
            maxLength={server ? 100 : undefined}
            value={query}
            onChange={(event) => changeQuery(event.target.value)}
          />
          <InputGroupAddon className="pl-3">
            <MagnifyingGlassIcon />
          </InputGroupAddon>
        </InputGroup>
        {active && (
          <Button
            type="button"
            variant="ghost"
            size="action"
            aria-label="Réinitialiser le tri et le filtre"
            onClick={() => {
              changeQuery("");
              table.resetSorting();
              search.current?.focus();
            }}
          >
            <ArrowCounterClockwiseIcon />
            <span className="hidden sm:inline">Réinitialiser</span>
          </Button>
        )}
      </div>
      <Table
        aria-label={label}
        comparison={comparison}
        aria-busy={server?.pending}
      >
        <TableHeader>
          {table.getHeaderGroups().map((group) => (
            <TableRow key={group.id}>
              {group.headers.map((header) => {
                const { column } = header;
                const sorted = column.getIsSorted();
                const numeric = column.columnDef.meta?.numeric;

                const Icon =
                  sorted === "asc"
                    ? ArrowUpIcon
                    : sorted === "desc"
                      ? ArrowDownIcon
                      : ArrowsDownUpIcon;

                const content = <table.FlexRender header={header} />;

                return (
                  <TableHead
                    key={header.id}
                    scope="col"
                    numeric={numeric}
                    aria-sort={
                      sorted === "asc"
                        ? "ascending"
                        : sorted === "desc"
                          ? "descending"
                          : undefined
                    }
                  >
                    {column.getCanSort() ? (
                      <Button
                        type="button"
                        variant="ghost"
                        className={cn(
                          "my-1 h-auto min-h-9 gap-1.5 px-2 py-1 text-inherit",
                          numeric ? "-mr-2" : "-ml-2",
                          sorted &&
                            "bg-atlas-soft text-atlas-ink hover:bg-atlas-soft hover:text-atlas-ink",
                        )}
                        onClick={column.getToggleSortingHandler()}
                      >
                        <span
                          className={
                            numeric
                              ? "max-w-40 whitespace-normal text-right wrap-anywhere"
                              : "text-left"
                          }
                        >
                          {content}
                        </span>
                        <Icon
                          aria-hidden="true"
                          weight={sorted ? "bold" : "regular"}
                          className={cn("size-3.5", !sorted && "text-hint")}
                        />
                      </Button>
                    ) : (
                      content
                    )}
                  </TableHead>
                );
              })}
            </TableRow>
          ))}
        </TableHeader>
        <TableBody>
          {rows.length ? (
            rows.map((row) => (
              <TableRow key={row.id}>
                {row.getAllCells().map((cell) => {
                  const meta = cell.column.columnDef.meta;
                  const content = <table.FlexRender cell={cell} />;

                  return meta?.rowHeader ? (
                    <TableHead key={cell.id} scope="row">
                      {content}
                    </TableHead>
                  ) : (
                    <TableCell key={cell.id} numeric={meta?.numeric}>
                      {content}
                    </TableCell>
                  );
                })}
              </TableRow>
            ))
          ) : (
            <TableRow>
              <TableCell
                colSpan={columns.length}
                className="h-24 text-center text-muted-foreground"
              >
                {server?.pending
                  ? "Chargement…"
                  : server?.failed
                    ? "Données indisponibles."
                    : query.trim()
                      ? "Aucun résultat pour ce filtre."
                      : emptyMessage}
              </TableCell>
            </TableRow>
          )}
        </TableBody>
      </Table>
    </div>
  );
}
