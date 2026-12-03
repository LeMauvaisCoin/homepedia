import { Input } from "@/components/ui/input";
import { explorerSearchSchema, type ExplorerSearch } from "./search";

const departmentCodes = [
  ...Array.from({ length: 95 }, (_, index) =>
    String(index + 1).padStart(2, "0"),
  ).filter((code) => code !== "20"),
  "2A",
  "2B",
  "971",
  "972",
  "973",
  "974",
  "976",
].toSorted();

interface ExplorerFiltersProps {
  search: ExplorerSearch;
  period: number | undefined;
  years: readonly number[];
  update: (patch: Partial<ExplorerSearch>, replace?: boolean) => void;
}

export function ExplorerFilters({
  search,
  period,
  years,
  update,
}: ExplorerFiltersProps) {
  return (
    <form
      className="explorer-filters"
      role="search"
      onSubmit={(event) => event.preventDefault()}
    >
      <label className="explorer-field explorer-search-field">
        Commune ou code INSEE
        <Input
          id="explorer-search"
          type="search"
          placeholder="Ex. Lyon ou 69123"
          aria-label="Rechercher une commune"
          maxLength={80}
          value={search.q ?? ""}
          onChange={(event) =>
            update({ q: event.target.value || undefined, page: 1 }, true)
          }
        />
      </label>
      <label className="explorer-field">
        Département
        <select
          value={search.department ?? ""}
          onChange={(event) =>
            update({ department: event.target.value || undefined, page: 1 })
          }
        >
          <option value="">Tous</option>
          {search.department &&
            !departmentCodes.includes(search.department) && (
              <option value={search.department}>{search.department}</option>
            )}
          {departmentCodes.map((code) => (
            <option key={code} value={code}>
              {code}
            </option>
          ))}
        </select>
      </label>
      <label className="explorer-field">
        Année des ventes
        <select
          value={period ?? ""}
          onChange={(event) =>
            update({ period: Number(event.target.value) || undefined })
          }
          disabled={years.length === 0}
        >
          {period === undefined && <option value="">Aucune année</option>}
          {period !== undefined && !years.includes(period) && (
            <option value={period}>{period} (indisponible)</option>
          )}
          {years.map((year) => (
            <option key={year} value={year}>
              {year}
            </option>
          ))}
        </select>
      </label>
      <label className="explorer-field">
        Type de bien
        <select
          value={search.property}
          onChange={(event) =>
            update({
              property: explorerSearchSchema.shape.property.parse(
                event.target.value,
              ),
            })
          }
        >
          <option value="Appartement">Appartement</option>
          <option value="Maison">Maison</option>
        </select>
      </label>
      <label className="explorer-field">
        Type de vente
        <select
          value={search.sale}
          onChange={(event) =>
            update({
              sale: explorerSearchSchema.shape.sale.parse(event.target.value),
            })
          }
        >
          <option value="Vente">Vente</option>
          <option value="VEFA">Vente en l’état futur d’achèvement</option>
        </select>
      </label>
    </form>
  );
}
