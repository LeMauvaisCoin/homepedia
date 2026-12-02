import { useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { catalogueOptions } from "./api";

const dateFormat = new Intl.DateTimeFormat("fr-FR", {
  dateStyle: "long",
  timeZone: "Europe/Paris",
});

export function ExplorerSources() {
  const catalogue = useQuery(catalogueOptions);
  const publication = catalogue.data?.sales_publication;

  const sources = [
    ...new Map(
      catalogue.data?.indicators.map(({ source }) => [source.code, source]),
    ).values(),
  ];

  return (
    <details id="explorer-source" className="explorer-sources">
      <summary>Sources et méthode</summary>
      {catalogue.isPending && <p role="status">Chargement du catalogue…</p>}
      {catalogue.isError && (
        <div role="alert">
          <p>Le catalogue des sources est indisponible.</p>
          <Button
            type="button"
            variant="outline"
            onClick={() => void catalogue.refetch()}
          >
            Réessayer
          </Button>
        </div>
      )}
      <ul>
        {sources.map((source) => (
          <li key={source.code}>
            <a href={source.homepage_url}>{source.name}</a> · {source.publisher}
            . {source.license}.
          </li>
        ))}
      </ul>
      {publication ? (
        <div>
          <p>
            Publication du{" "}
            {dateFormat.format(new Date(publication.published_at))}. Millésime
            géographique {publication.geography_version}.
          </p>
          <ul>
            {publication.datasets.map((dataset) => (
              <li key={`${dataset.source_code}-${dataset.version}`}>
                {dataset.source_code}, version {dataset.version}, collecte du{" "}
                {dateFormat.format(new Date(dataset.collected_at))}.
              </li>
            ))}
          </ul>
        </div>
      ) : (
        catalogue.isSuccess && <p>Aucune publication de ventes disponible.</p>
      )}
      {catalogue.data && (
        <div>
          <p>{catalogue.data.method}</p>
          <p>{catalogue.data.limits}</p>
          <dl>
            {catalogue.data.indicators.map((indicator) => (
              <div key={indicator.code}>
                <dt>
                  {indicator.label} ({indicator.unit})
                </dt>
                <dd>{indicator.definition}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}
    </details>
  );
}
