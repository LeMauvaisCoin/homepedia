import type { Comparison } from "@homepedia/api-client";
import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, Tooltip, XAxis, YAxis } from "recharts";
import { Button } from "@/components/ui/button";
import { ChartContainer } from "@/components/ui/chart";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { comparisonOptions } from "./api";
import { countFormat, formatUnit } from "./format";
import type { ExplorerSearch } from "./search";

interface ComparisonProps {
  search: ExplorerSearch;
  period: number | undefined;
  onRemove: (code: string) => void;
  onExplore: () => void;
}

interface ChartDatum {
  code: string;
  commune: string;
  ventes: number | null;
  prix: number | null;
}

function ComparisonChart({
  data,
  metric,
}: {
  data: ChartDatum[];
  metric: "ventes" | "prix";
}) {
  const title = metric === "ventes" ? "Nombre de ventes" : "Prix médian au m²";

  return (
    <figure>
      <figcaption>{title}</figcaption>
      <ChartContainer>
        <BarChart data={data} accessibilityLayer>
          <CartesianGrid vertical={false} stroke="var(--atlas-line)" />
          <XAxis dataKey="code" tickLine={false} axisLine={false} />
          <YAxis
            width={metric === "prix" ? 62 : 38}
            allowDecimals={false}
            tickLine={false}
            axisLine={false}
            tickFormatter={(value: number) =>
              metric === "prix" ? formatUnit(value) : countFormat.format(value)
            }
          />
          <Tooltip
            labelFormatter={(code) =>
              typeof code === "string"
                ? (data.find((row) => row.code === code)?.commune ?? code)
                : ""
            }
            formatter={(value) => [
              value == null
                ? "Non disponible"
                : metric === "prix"
                  ? formatUnit(Number(value), "€/m²")
                  : countFormat.format(Number(value)),
              title,
            ]}
          />
          <Bar
            dataKey={metric}
            fill="var(--atlas-accent)"
            radius={[4, 4, 0, 0]}
            isAnimationActive={false}
          />
        </BarChart>
      </ChartContainer>
    </figure>
  );
}

function ComparisonData({ data }: { data: Comparison }) {
  const chartData = data.items.map(({ territory, observation }) => ({
    code: territory.code,
    commune: territory.name,
    ventes: observation?.sales_count ?? null,
    prix: observation?.median_price_m2 ?? null,
  }));

  return (
    <>
      {chartData.some(({ ventes }) => ventes !== null) && (
        <div className="explorer-charts">
          <ComparisonChart data={chartData} metric="ventes" />
          {chartData.some(({ prix }) => prix !== null) && (
            <ComparisonChart data={chartData} metric="prix" />
          )}
        </div>
      )}
      <Table aria-label="Indicateurs de ventes comparés">
        <TableHeader>
          <TableRow>
            <TableHead scope="col">Commune</TableHead>
            <TableHead scope="col" numeric>
              Ventes
            </TableHead>
            <TableHead scope="col" numeric>
              Prix médian au m²
            </TableHead>
            <TableHead scope="col" numeric>
              Quartiles au m²
            </TableHead>
            <TableHead scope="col" numeric>
              Prix médian
            </TableHead>
            <TableHead scope="col" numeric>
              Surface médiane
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {data.items.map(({ territory, observation, status }) => (
            <TableRow key={territory.code}>
              <TableCell>
                <span className="explorer-result-name">{territory.name}</span>
                <span className="explorer-result-code">{territory.code}</span>
                {status === "missing" && (
                  <span className="explorer-result-code">
                    Données absentes pour cette année
                  </span>
                )}
                {status === "low_count" && (
                  <span className="explorer-limited">Faible effectif</span>
                )}
              </TableCell>
              <TableCell numeric>
                {observation
                  ? countFormat.format(observation.sales_count)
                  : "Non disponible"}
              </TableCell>
              <TableCell numeric>
                {formatUnit(observation?.median_price_m2, "€/m²")}
              </TableCell>
              <TableCell numeric>
                {observation?.q25_price_m2 != null &&
                observation.q75_price_m2 != null
                  ? `${formatUnit(observation.q25_price_m2, "€/m²")} à ${formatUnit(observation.q75_price_m2, "€/m²")}`
                  : "Non disponibles"}
              </TableCell>
              <TableCell numeric>
                {formatUnit(observation?.median_price)}
              </TableCell>
              <TableCell numeric>
                {formatUnit(observation?.median_surface, "m²")}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </>
  );
}

export default function ExplorerComparison({
  search,
  period,
  onRemove,
  onExplore,
}: ComparisonProps) {
  const canCompare = search.compare.length >= 2;

  const comparison = useQuery({
    ...comparisonOptions(search, period),
    enabled: canCompare,
    retry: false,
  });

  const result = comparison.data;

  const knownTerritories =
    result?.items.map(({ territory }) => territory) ?? [];

  return (
    <section
      className="explorer-comparison-panel"
      aria-labelledby="comparison-heading"
    >
      <div className="explorer-section-heading">
        <div>
          <h2 id="comparison-heading">Comparer les communes</h2>
          <p>
            Les indicateurs portent sur la même année et les mêmes types de bien
            et de vente.
          </p>
        </div>
        <Button type="button" variant="outline" onClick={onExplore}>
          Revenir à la liste
        </Button>
      </div>
      {search.compare.length > 0 && (
        <ul className="explorer-selection" aria-label="Communes retenues">
          {search.compare.map((code) => {
            const name =
              knownTerritories.find((territory) => territory.code === code)
                ?.name ?? code;

            return (
              <li key={code}>
                <span>{name}</span>
                <Button
                  type="button"
                  size="icon-sm"
                  variant="ghost"
                  aria-label={`Retirer ${name}`}
                  onClick={() => onRemove(code)}
                >
                  ×
                </Button>
              </li>
            );
          })}
        </ul>
      )}
      {!canCompare && (
        <p className="explorer-notice">
          Ajoutez de deux à quatre communes depuis la liste.
        </p>
      )}
      {canCompare && comparison.isPending && (
        <p className="explorer-notice" role="status">
          Chargement de la comparaison…
        </p>
      )}
      {comparison.isError && (
        <div className="explorer-notice" role="alert">
          <p>
            {comparison.error.status === 404
              ? "Une commune de la sélection est indisponible. Retirez-la ou choisissez une autre commune."
              : "La comparaison est momentanément indisponible."}
          </p>
          {comparison.error.status !== 404 && (
            <Button
              type="button"
              variant="outline"
              onClick={() => void comparison.refetch()}
            >
              Réessayer
            </Button>
          )}
        </div>
      )}
      {result && (
        <>
          {result.year === null && (
            <p className="explorer-notice">Aucune année de ventes publiée.</p>
          )}
          {result.year !== null &&
            !result.publication?.years.includes(result.year) && (
              <p className="explorer-notice">
                L’année {result.year} est indisponible pour la comparaison.
                Choisissez une année publiée.
              </p>
            )}
          <ComparisonData data={result} />
          <p className="explorer-enrichments">
            Revenus, DPE, équipements et risques : données non publiées.
          </p>
        </>
      )}
    </section>
  );
}
