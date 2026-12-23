import {
  listCollectionManifests,
  listCollectionPublications,
  listCollectionRejections,
} from "@homepedia/api-client";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import {
  dateTime,
  ManifestTable,
  PageButtons,
  RejectionTable,
} from "./collection-tables";
import { useCollectionTable } from "./use-collection-table";
import type { SessionToken } from "./collection-live";

export function CurrentPublications({ getToken }: { getToken: SessionToken }) {
  const publication = useQuery({
    queryKey: ["publications"],
    queryFn: async ({ signal }) =>
      (
        await listCollectionPublications({
          auth: (await getToken()) ?? undefined,
          signal,
          throwOnError: true,
        })
      ).data,
    refetchInterval: 30_000,
  });

  return (
    <section
      data-collection-publications=""
      aria-labelledby="publication-title"
    >
      <h3 id="publication-title">Publications en vigueur</h3>
      {publication.isPending && (
        <p role="status">Chargement des publications…</p>
      )}
      {publication.isError && (
        <p role="alert">Impossible de vérifier les publications.</p>
      )}
      {publication.data?.length === 0 && <p>Aucune publication active.</p>}
      {publication.data?.map((row) => (
        <dl key={row.id}>
          <div>
            <dt>Périmètre</dt>
            <dd>
              {row.scope} (#{row.id})
            </dd>
          </div>
          <div>
            <dt>Publiée le</dt>
            <dd>{dateTime.format(new Date(row.published_at))}</dd>
          </div>
          <div>
            <dt>Géographie</dt>
            <dd>{row.geography_version}</dd>
          </div>
          {!!row.datasets.length && (
            <div>
              <dt>Sources</dt>
              <dd>
                {row.datasets
                  .map((dataset) => `${dataset.source_code} ${dataset.version}`)
                  .join(", ")}
              </dd>
            </div>
          )}
        </dl>
      ))}
    </section>
  );
}

export function CollectionMetadata({
  getToken,
  manifestRun,
  clearManifest,
}: {
  getToken: SessionToken;
  manifestRun: string | null;
  clearManifest: () => void;
}) {
  const files = useCollectionTable(["title", "status", "run_at"]);

  const rejects = useCollectionTable([
    "dataset",
    "year",
    "reason",
    "mutations",
    "run",
  ]);

  const [showRejections, setShowRejections] = useState(false);

  const manifests = useQuery({
    queryKey: ["manifests", manifestRun, files.params],
    queryFn: async ({ signal }) =>
      (
        await listCollectionManifests({
          auth: (await getToken()) ?? undefined,
          query: { limit: 20, ...files.params, run: manifestRun ?? undefined },
          signal,
          throwOnError: true,
        })
      ).data,
    enabled: !showRejections,
    refetchInterval: 30_000,
  });

  const rejections = useQuery({
    queryKey: ["rejections", rejects.params],
    queryFn: async ({ signal }) =>
      (
        await listCollectionRejections({
          auth: (await getToken()) ?? undefined,
          query: { limit: 20, ...rejects.params },
          signal,
          throwOnError: true,
        })
      ).data,
    enabled: showRejections,
    refetchInterval: 30_000,
  });

  const query = showRejections ? rejections : manifests;

  const { offset, setOffset, controls } = showRejections ? rejects : files;
  const server = controls(query.isPending, query.isError);

  return (
    <section data-collection-section="" aria-labelledby="collection-metadata">
      <h3 id="collection-metadata">Manifestes et rejets</h3>
      <div className="flex flex-wrap gap-2">
        <Button
          type="button"
          aria-pressed={!showRejections}
          variant={showRejections ? "outline" : "default"}
          onClick={() => setShowRejections(false)}
        >
          Fichiers collectés
        </Button>
        <Button
          type="button"
          aria-pressed={showRejections}
          variant={showRejections ? "default" : "outline"}
          onClick={() => setShowRejections(true)}
        >
          Rejets des traitements
        </Button>
      </div>
      {manifestRun && !showRejections && (
        <p>
          Collecte {manifestRun}{" "}
          <Button type="button" variant="link" onClick={clearManifest}>
            Afficher toutes les collectes
          </Button>
        </p>
      )}
      {query.isError && (
        <p role="alert">Les données de traçabilité sont indisponibles.</p>
      )}
      {showRejections ? (
        <RejectionTable server={server} items={rejections.data?.items ?? []} />
      ) : (
        <ManifestTable server={server} items={manifests.data?.items ?? []} />
      )}
      {query.data && (offset > 0 || query.data.total > 20) && (
        <PageButtons
          offset={offset}
          hasMore={offset + 20 < query.data.total}
          goTo={setOffset}
        />
      )}
    </section>
  );
}
