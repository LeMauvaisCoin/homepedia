import type { ManifestEntry, RejectionSummary } from "@homepedia/api-client";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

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

export function ManifestTable({ items }: { items: ManifestEntry[] }) {
  if (!items.length) return <p>Aucun fichier dans les manifestes.</p>;

  return (
    <Table aria-label="Fichiers des manifestes">
      <TableHeader>
        <TableRow>
          <TableHead>Fichier</TableHead>
          <TableHead>État</TableHead>
          <TableHead>Collecte</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {items.map((item) => (
          <TableRow key={JSON.stringify([item.run, item.key])}>
            <TableCell>
              {item.title}
              <details>
                <summary>Provenance du fichier</summary>
                <div data-collection-note="">{item.key}</div>
                {item.source_url && (
                  <div data-collection-note="">{item.source_url}</div>
                )}
                {item.last_modified && (
                  <div>Modifié le {item.last_modified}</div>
                )}
                {item.sha256 && <div>SHA-256 {item.sha256}</div>}
                {item.size != null && (
                  <div>{item.size.toLocaleString("fr-FR")} octets</div>
                )}
              </details>
            </TableCell>
            <TableCell>
              {item.status === "uploaded" && "Collecté"}
              {item.status === "skipped" && "Déjà présent"}
              {item.status === "failed" && "Échec"}
              {item.error && <div data-collection-note="">{item.error}</div>}
            </TableCell>
            <TableCell>{dateTime.format(new Date(item.run_at))}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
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

export function RejectionTable({ items }: { items: RejectionSummary[] }) {
  if (!items.length) return <p>Aucun rejet enregistré.</p>;

  return (
    <Table aria-label="Rejets des traitements">
      <TableHeader>
        <TableRow>
          <TableHead>Jeu de données</TableHead>
          <TableHead>Année</TableHead>
          <TableHead>Motif</TableHead>
          <TableHead numeric>Mutations</TableHead>
          <TableHead>Traitement</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {items.map((item) => (
          <TableRow
            key={JSON.stringify([
              item.run,
              item.dataset,
              item.year,
              item.reason,
            ])}
          >
            <TableCell>
              {item.dataset} {item.version && <span>({item.version})</span>}
            </TableCell>
            <TableCell>{item.year ?? "Non renseignée"}</TableCell>
            <TableCell>
              {rejectionReasons.get(item.reason) ?? item.reason}
            </TableCell>
            <TableCell numeric>
              {item.mutations?.toLocaleString("fr-FR") ?? "Non renseigné"}
            </TableCell>
            <TableCell>{item.run}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
