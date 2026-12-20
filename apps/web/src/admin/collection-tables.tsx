import type {
  CollectionRun,
  ManifestEntry,
  RejectionSummary,
} from "@homepedia/api-client";
import { Button } from "@/components/ui/button";
import {
  DataTable,
  dataTableColumns,
  type ServerTableControls,
} from "@/components/ui/data-table";

export const dateTime = new Intl.DateTimeFormat("fr-FR", {
  dateStyle: "short",
  timeStyle: "short",
});

export function PageButtons({
  offset,
  hasMore,
  goTo,
}: {
  offset: number;
  hasMore: boolean;
  goTo: (offset: number) => void;
}) {
  return (
    <div className="flex items-center justify-between gap-3">
      <Button
        type="button"
        variant="outline"
        disabled={!offset}
        onClick={() => goTo(offset - 20)}
      >
        Précédent
      </Button>
      <span className="text-sm">Page {offset / 20 + 1}</span>
      <Button
        type="button"
        variant="outline"
        disabled={!hasMore}
        onClick={() => goTo(offset + 20)}
      >
        Suivant
      </Button>
    </div>
  );
}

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

interface RunActions {
  canRequest: boolean;
  onRetry: (run: CollectionRun) => void;
  onManifest: (manifest: string) => void;
}

const runColumn = dataTableColumns<CollectionRun & RunActions>();

const runColumns = runColumn.columns([
  runColumn.accessor("id", {
    header: "Collecte",
    cell: ({ row: { original: run } }) => (
      <>
        <strong>
          #{run.id} {run.source}
        </strong>
        <div data-collection-note="">
          {run.snapshot_day} · {run.requested_by}
        </div>
        {run.retry_of != null && (
          <div>Relance de la collecte #{run.retry_of}</div>
        )}
      </>
    ),
  }),
  runColumn.accessor("requested_at", {
    header: "Demandée le",
    cell: ({ getValue }) => dateTime.format(new Date(getValue())),
  }),
  runColumn.accessor("status", {
    header: "État",
    cell: ({ row: { original: run } }) => {
      const { failure } = run;

      return (
        <>
          <span data-collection-state="" data-state={run.status}>
            {statusNames[run.status]}
          </span>
          {failure && (
            <div data-collection-note="">
              {failureNames.get(failure) ?? "La collecte a échoué."}
            </div>
          )}
        </>
      );
    },
  }),
  runColumn.accessor("completed_files", {
    header: "Fichiers traités",
    cell: ({ row: { original: run } }) =>
      run.total_files == null ? (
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
      ),
  }),
  runColumn.display({
    id: "actions",
    header: "Actions",
    cell: ({ row: { original: run } }) => {
      const { canRequest, onRetry, onManifest, manifest_run: manifest } = run;

      const retryable =
        !run.retried && ["failed", "stalled", "aborted"].includes(run.status);

      return (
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
      );
    },
  }),
]);

export function RunTable({
  runs,
  server,
  ...actions
}: RunActions & { runs: CollectionRun[]; server: ServerTableControls }) {
  return (
    <DataTable
      server={server}
      aria-label="Historique des collectes"
      filterPlaceholder="Filtrer par source ou numéro"
      data={runs.slice(0, 20).map((run) => ({ ...run, ...actions }))}
      columns={runColumns}
      getRowId={(run) => String(run.id)}
      emptyMessage="Aucune collecte demandée depuis cette page."
    />
  );
}

const manifestColumn = dataTableColumns<ManifestEntry>();

const manifestColumns = manifestColumn.columns([
  manifestColumn.accessor("title", {
    header: "Fichier",
    cell: ({ row: { original: item } }) => (
      <>
        {item.title}
        <details>
          <summary>Provenance du fichier</summary>
          <div data-collection-note="">{item.key}</div>
          {item.source_url && (
            <div data-collection-note="">{item.source_url}</div>
          )}
          {item.last_modified && <div>Modifié le {item.last_modified}</div>}
          {item.sha256 && <div>SHA-256 {item.sha256}</div>}
          {item.size != null && (
            <div>{item.size.toLocaleString("fr-FR")} octets</div>
          )}
        </details>
      </>
    ),
  }),
  manifestColumn.accessor("status", {
    header: "État",
    cell: ({ row: { original: item } }) => (
      <>
        {item.status === "uploaded" && "Collecté"}
        {item.status === "skipped" && "Déjà présent"}
        {item.status === "failed" && "Échec"}
        {item.error && <div data-collection-note="">{item.error}</div>}
      </>
    ),
  }),
  manifestColumn.accessor("run_at", {
    header: "Collecte",
    cell: ({ getValue }) => dateTime.format(new Date(getValue())),
  }),
]);

export function ManifestTable({
  items,
  server,
}: {
  server: ServerTableControls;
  items: ManifestEntry[];
}) {
  return (
    <DataTable
      server={server}
      aria-label="Fichiers des manifestes"
      filterPlaceholder="Filtrer les fichiers"
      data={items}
      columns={manifestColumns}
      getRowId={(item) => JSON.stringify([item.run, item.key])}
      emptyMessage="Aucun fichier dans les manifestes."
    />
  );
}

const rejectionReasons = new Map([
  ["multi_commune", "Plusieurs communes"],
  ["out_of_cog", "Code géographique absent du COG"],
  ["not_a_sale", "Mutation hors vente"],
  ["multi_disposition", "Plusieurs dispositions"],
  ["missing_or_multiple_price", "Prix manquant ou multiple"],
  ["symbolic_price", "Prix symbolique"],
  ["ambiguous_repeat", "Répétition ambiguë"],
  ["multi_unit_or_mixed", "Plusieurs logements ou types de biens"],
  ["not_residential", "Bien non résidentiel"],
  ["surface_out_of_range", "Surface hors limites"],
  ["price_m2_out_of_range", "Prix au m² hors limites"],
]);

const rejectionColumn = dataTableColumns<RejectionSummary>();

const rejectionColumns = rejectionColumn.columns([
  rejectionColumn.accessor("dataset", {
    header: "Jeu de données",
    cell: ({ row: { original: item } }) => (
      <>
        {item.dataset} {item.version && <span>({item.version})</span>}
      </>
    ),
  }),
  rejectionColumn.accessor("year", {
    header: "Année",
    cell: ({ getValue }) => getValue() ?? "Non renseignée",
  }),
  rejectionColumn.accessor("reason", {
    header: "Motif",
    cell: ({ getValue }) => rejectionReasons.get(getValue()) ?? getValue(),
  }),
  rejectionColumn.accessor("mutations", {
    header: "Mutations",
    meta: { numeric: true },
    cell: ({ getValue }) =>
      getValue()?.toLocaleString("fr-FR") ?? "Non renseigné",
  }),
  rejectionColumn.accessor("run", { header: "Traitement" }),
]);

export function RejectionTable({
  items,
  server,
}: {
  server: ServerTableControls;
  items: RejectionSummary[];
}) {
  return (
    <DataTable
      server={server}
      aria-label="Rejets des traitements"
      filterPlaceholder="Filtrer par jeu de données"
      data={items}
      columns={rejectionColumns}
      getRowId={(item) =>
        JSON.stringify([item.run, item.dataset, item.year, item.reason])
      }
      emptyMessage="Aucun rejet enregistré."
    />
  );
}
