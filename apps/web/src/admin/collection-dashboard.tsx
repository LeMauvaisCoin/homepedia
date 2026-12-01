import {
  type CollectionRun,
  type CollectionUpdate,
  listCollectionRuns,
  listCollectionSources,
  queueCollectionRun,
} from "@homepedia/api-client";
import {
  QueryClient,
  QueryClientProvider,
  useMutation,
  useQuery,
} from "@tanstack/react-query";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { collectionHistoryPage } from "./collection-history";
import { type SessionToken, useCollectionLive } from "./collection-live";
import { CollectionMetadata, CurrentPublications } from "./collection-metadata";
import { dateTime, PageButtons } from "./collection-tables";
import "./collection.css";

const statusNames: Record<CollectionRun["status"], string> = {
  todo: "En attente",
  doing: "En cours",
  stalled: "Interrompue",
  failed: "Échec",
  succeeded: "Terminée",
  cancelled: "Annulée",
  aborted: "Arrêtée",
};

const failureNames = new Map([
  [
    "Worker lost before collection finished",
    "Le service s’est arrêté avant la fin de la collecte.",
  ],
  [
    "Some source files failed. See the collection manifest.",
    "Certains fichiers ont échoué. Consultez le manifeste.",
  ],
  [
    "Source is no longer in the collection catalogue.",
    "Cette source a été retirée du catalogue.",
  ],
  [
    "The source did not return any files.",
    "La source n’a renvoyé aucun fichier.",
  ],
  [
    "The collector stopped before it could finish.",
    "Le collecteur s’est arrêté avant la fin.",
  ],
  ["Collection worker interrupted", "La collecte a été interrompue."],
  [
    "Collection exceeded its time limit",
    "La collecte a dépassé la durée maximale.",
  ],
]);

function RunRow({
  run,
  canRequest,
  onRetry,
  onManifest,
}: {
  run: CollectionRun;
  canRequest: boolean;
  onRetry: (run: CollectionRun) => void;
  onManifest: (manifest: string) => void;
}) {
  const retryable =
    !run.retried && ["failed", "stalled", "aborted"].includes(run.status);

  const failure = run.failure;
  const manifest = run.manifest_run;

  return (
    <TableRow>
      <TableCell>
        <strong>
          #{run.id} {run.source}
        </strong>
        <div data-collection-note="">
          {run.snapshot_day} · {run.requested_by}
        </div>
        {run.retry_of != null && (
          <div>Relance de la collecte #{run.retry_of}</div>
        )}
      </TableCell>
      <TableCell>{dateTime.format(new Date(run.requested_at))}</TableCell>
      <TableCell>
        <span data-collection-state="" data-state={run.status}>
          {statusNames[run.status]}
        </span>
        {failure && (
          <div data-collection-note="">
            {failureNames.get(failure) ?? "La collecte a échoué."}
          </div>
        )}
      </TableCell>
      <TableCell>
        {run.total_files == null ? (
          "Non disponible"
        ) : (
          <div data-collection-progress="">
            <progress
              aria-label={`Fichiers traités pour la collecte ${run.id}`}
              max={Math.max(run.total_files, 1)}
              value={run.completed_files}
            />
            <span>
              {run.completed_files}/{run.total_files}
            </span>
          </div>
        )}
      </TableCell>
      <TableCell>
        <div className="flex items-center gap-1">
          {retryable && (
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={!canRequest}
              onClick={() => onRetry(run)}
            >
              Relancer
            </Button>
          )}
          {manifest && (
            <Button
              type="button"
              size="sm"
              variant="link"
              onClick={() => onManifest(manifest)}
            >
              Manifeste
            </Button>
          )}
        </div>
      </TableCell>
    </TableRow>
  );
}

function CollectionPanel({ getToken }: { getToken: SessionToken }) {
  const [source, setSource] = useState("");
  const [offset, setOffset] = useState(0);
  const [manifestRun, setManifestRun] = useState<string | null>(null);
  const [lastUpdate, setLastUpdate] = useState<CollectionUpdate>();
  const live = useCollectionLive(getToken, setLastUpdate);

  const history = useQuery({
    queryKey: ["runs", offset],
    queryFn: async ({ signal }) =>
      (
        await listCollectionRuns({
          auth: (await getToken()) ?? undefined,
          query: { limit: 21, offset },
          signal,
          throwOnError: true,
        })
      ).data,
    enabled: !live || offset > 0,
    refetchInterval: 10_000,
  });

  const historyPage = collectionHistoryPage(
    offset,
    live ? lastUpdate : undefined,
    history,
  );

  const status =
    historyPage.state === "ready" ? historyPage.snapshot : undefined;

  const sources = useQuery({
    queryKey: ["sources"],
    queryFn: async ({ signal }) =>
      (
        await listCollectionSources({
          auth: (await getToken()) ?? undefined,
          signal,
          throwOnError: true,
        })
      ).data,
  });

  const request = useMutation({
    mutationFn: async (body: { source: string; retry_of?: number }) => {
      const result = await queueCollectionRun({
        auth: (await getToken()) ?? undefined,
        body,
      });

      return { status: result.response?.status, id: result.data?.id };
    },
  });

  const canRequest = !request.isPending;

  const worker =
    (live ? lastUpdate : history.data)?.worker ?? lastUpdate?.worker;

  const sourceActive = (live ? lastUpdate : status)?.runs.some(
    (run) =>
      run.source === source &&
      ["todo", "doing", "stalled"].includes(run.status),
  );

  function sendRequest(body: { source: string; retry_of?: number }) {
    request.mutate(body, {
      onSuccess: ({ id }) => {
        if (id) {
          setOffset(0);

          if (!live && offset === 0) void history.refetch();
        }
      },
    });
  }

  return (
    <article data-collection-admin="">
      <h2>Administration des collectes</h2>
      <div data-collection-overview="">
        <section data-collection-control="" aria-labelledby="worker-status">
          <div data-collection-worker="">
            <h3 id="worker-status">Service de collecte</h3>
            <p
              data-collection-state=""
              aria-live="polite"
              data-state={worker?.available ? "succeeded" : "stalled"}
            >
              {worker
                ? worker.available
                  ? "Disponible"
                  : "Indisponible"
                : "État inconnu"}
            </p>
            <p data-collection-note="">
              {live ? "Suivi en direct" : "Connexion au suivi en direct…"}
              {worker?.last_heartbeat &&
                ` · Dernier signal le ${dateTime.format(new Date(worker.last_heartbeat))}`}
            </p>
          </div>

          <form
            data-collection-launch=""
            onSubmit={(event) => {
              event.preventDefault();

              if (source && canRequest && !sourceActive)
                sendRequest({ source });
            }}
          >
            <label htmlFor="collection-source">Source à collecter</label>
            <div className="flex flex-wrap gap-2">
              <select
                id="collection-source"
                value={source}
                onChange={(event) => setSource(event.target.value)}
                disabled={!sources.data}
              >
                <option value="">Choisir une source</option>
                {sources.data?.map((item) => (
                  <option key={item.code} value={item.code}>
                    {item.code} · {item.title}
                  </option>
                ))}
              </select>
              <Button
                type="submit"
                disabled={!source || !canRequest || sourceActive}
              >
                Lancer la collecte
              </Button>
            </div>
            {sources.isError && (
              <p role="alert">
                Impossible de charger le catalogue des sources.
              </p>
            )}
            {request.data?.id != null && (
              <p role="status">
                Collecte #{request.data.id} ajoutée à la file.
              </p>
            )}
            {request.data?.status === 409 && (
              <p role="alert">
                Une collecte pour cette source est déjà active ou la relance est
                indisponible.
              </p>
            )}
            {(request.isError ||
              (request.data &&
                !request.data.id &&
                request.data.status !== 409)) && (
              <p role="alert">Impossible de demander la collecte.</p>
            )}
          </form>
        </section>

        <CurrentPublications getToken={getToken} />
      </div>

      <section data-collection-section="" aria-labelledby="collection-history">
        <h3 id="collection-history">Historique des collectes</h3>
        {historyPage.state === "pending" && (
          <p role="status">Chargement de l’historique…</p>
        )}
        {historyPage.state === "error" && (
          <div className="flex flex-wrap items-center gap-2">
            <p role="alert">Cette page de l’historique est indisponible.</p>
            <Button
              type="button"
              variant="outline"
              onClick={() => {
                void history.refetch();
              }}
            >
              Réessayer
            </Button>
          </div>
        )}
        {!!status?.runs.length && (
          <Table aria-label="Historique des collectes">
            <TableHeader>
              <TableRow>
                <TableHead>Collecte</TableHead>
                <TableHead>Demandée le</TableHead>
                <TableHead>État</TableHead>
                <TableHead>Fichiers traités</TableHead>
                <TableHead>Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {status.runs.slice(0, 20).map((run) => (
                <RunRow
                  key={run.id}
                  run={run}
                  canRequest={
                    canRequest &&
                    ((offset === 0 && live) || !history.isFetching)
                  }
                  onRetry={(previous) =>
                    sendRequest({
                      source: previous.source,
                      retry_of: previous.id,
                    })
                  }
                  onManifest={(runId) => {
                    setManifestRun(runId);
                    document
                      .getElementById("collection-metadata")
                      ?.scrollIntoView();
                  }}
                />
              ))}
            </TableBody>
          </Table>
        )}
        {status?.runs.length === 0 && (
          <p>Aucune collecte demandée depuis cette page.</p>
        )}
        {(offset > 0 || (status?.runs.length ?? 0) > 20) && (
          <PageButtons
            offset={offset}
            hasMore={(status?.runs.length ?? 0) > 20}
            goTo={setOffset}
          />
        )}
      </section>

      <CollectionMetadata
        key={manifestRun ?? "all"}
        getToken={getToken}
        manifestRun={manifestRun}
        clearManifest={() => setManifestRun(null)}
      />
    </article>
  );
}

export function CollectionDashboard({ getToken }: { getToken: SessionToken }) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: { gcTime: 0, retry: 1 },
          mutations: { gcTime: 0 },
        },
      }),
  );

  return (
    <QueryClientProvider client={client}>
      <CollectionPanel getToken={getToken} />
    </QueryClientProvider>
  );
}
