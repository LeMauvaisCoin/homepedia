import type { SalesObservation, Territory } from "@homepedia/api-client";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { countFormat, formatUnit } from "./format";
import { salesStatus } from "./observations";
import type { ExplorerSearch } from "./search";

interface TerritoryResultsProps {
  territories: Territory[];
  observations: ReadonlyMap<string, SalesObservation>;
  selected: string | undefined;
  comparison: string[];
  onSelect: (code: string) => void;
  onToggle: (code: string) => void;
  indicatorsPending: boolean;
}

export function TerritoryResults({
  territories,
  observations,
  selected,
  comparison,
  onSelect,
  onToggle,
  indicatorsPending,
}: TerritoryResultsProps) {
  return (
    <Table aria-label="Résultats de la recherche">
      <TableHeader>
        <TableRow>
          <TableHead scope="col">Commune</TableHead>
          <TableHead scope="col" numeric>
            Ventes
          </TableHead>
          <TableHead scope="col" numeric>
            Prix médian au m²
          </TableHead>
          <TableHead scope="col">
            <span className="sr-only">Comparaison</span>
          </TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {territories.map((territory) => {
          const observation = observations.get(territory.code);
          const isCompared = comparison.includes(territory.code);
          const isSelected = selected === territory.code;
          const status = salesStatus(observation);

          return (
            <TableRow key={territory.code} data-selected={isSelected}>
              <TableCell>
                <button
                  type="button"
                  className="explorer-result-name"
                  aria-pressed={isSelected}
                  onClick={() => onSelect(territory.code)}
                >
                  {territory.name}
                </button>
                <span className="explorer-result-code">{territory.code}</span>
              </TableCell>
              <TableCell numeric>
                {observation
                  ? countFormat.format(observation.sales_count)
                  : "–"}
              </TableCell>
              <TableCell numeric>
                {status === "limited" ? (
                  <span className="explorer-limited">Faible effectif</span>
                ) : indicatorsPending ? (
                  "–"
                ) : (
                  formatUnit(observation?.median_price_m2)
                )}
              </TableCell>
              <TableCell>
                <Button
                  size="icon"
                  variant={isCompared ? "default" : "outline"}
                  aria-label={`Comparer ${territory.name}`}
                  aria-pressed={isCompared}
                  disabled={comparison.length >= 4 && !isCompared}
                  onClick={() => onToggle(territory.code)}
                >
                  {isCompared ? "✓" : "+"}
                </Button>
              </TableCell>
            </TableRow>
          );
        })}
      </TableBody>
    </Table>
  );
}

interface ResultsPaginationProps {
  page: number;
  pageCount: number;
  total: number;
  update: (patch: Partial<ExplorerSearch>) => void;
}

export function ResultsPagination({
  page,
  pageCount,
  total,
  update,
}: ResultsPaginationProps) {
  return (
    <footer className="explorer-pagination">
      <p aria-live="polite">
        {countFormat.format(total)} {total === 1 ? "commune" : "communes"}
        {pageCount > 1 && (
          <span>
            {" "}
            · Page {page} sur {pageCount}
          </span>
        )}
      </p>
      <div>
        <Button
          type="button"
          variant="outline"
          disabled={page <= 1}
          onClick={() => update({ page: page - 1 })}
        >
          Précédent
        </Button>
        <Button
          type="button"
          variant="outline"
          disabled={page >= pageCount}
          onClick={() => update({ page: page + 1 })}
        >
          Suivant
        </Button>
      </div>
    </footer>
  );
}
