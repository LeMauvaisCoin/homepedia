import {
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
import { collectionHistoryPage } from "./collection-history";
import { type SessionToken, useCollectionLive } from "./collection-live";
import { CollectionMetadata, CurrentPublications } from "./collection-metadata";
import { dateTime, PageButtons, RunTable } from "./collection-tables";
import { useCollectionTable } from "./use-collection-table";
import "./collection.css";

function CollectionPanel({ getToken }: { getToken: SessionToken }) {
  const [source, setSource] = useState("");

  const table = useCollectionTable([
    "id",
    "requested_at",
    "status",
    "completed_files",
  ]);

  const { offset, setOffset } = table;
  const [manifestRun, setManifestRun] = useState<string | null>(null);
  const [lastUpdate, setLastUpdate] = useState<CollectionUpdate>();
  const live = useCollectionLive(getToken, setLastUpdate);

  const showLive = live && table.isDefault && offset === 0;

  const history = useQuery({
    queryKey: ["runs", table.params],
    queryFn: async ({ signal }) =>
      (
        await listCollectionRuns({
          auth: (await getToken()) ?? undefined,
          query: { limit: 21, ...table.params },
          signal,
          throwOnError: true,
        })
      ).data,
    enabled: !showLive,
    refetchInterval: 10_000,
  });

  const historyPage = collectionHistoryPage(
    offset,
    showLive ? lastUpdate : undefined,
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

          if (!showLive && offset === 0) void history.refetch();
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
        <RunTable
          server={table.controls(
            historyPage.state === "pending",
            historyPage.state === "error",
          )}
          runs={status?.runs ?? []}
          canRequest={canRequest && (showLive || !history.isFetching)}
          onRetry={(previous) =>
            sendRequest({
              source: previous.source,
              retry_of: previous.id,
            })
          }
          onManifest={(runId) => {
            setManifestRun(runId);
            document.getElementById("collection-metadata")?.scrollIntoView();
          }}
        />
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
