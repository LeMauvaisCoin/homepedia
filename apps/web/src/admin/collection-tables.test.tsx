import { expect, test } from "bun:test";
import type { CollectionRun } from "@homepedia/api-client";
import { renderToStaticMarkup } from "react-dom/server";
import type { ServerTableControls } from "@/components/ui/data-table";
import { ManifestTable, RejectionTable, RunTable } from "./collection-tables";

const server: ServerTableControls = {
  sorting: [],
  query: "",
  pending: false,
  failed: false,
  onSortingChange: () => {},
  onQueryChange: () => {},
};

test("keeps actions and progress on the first twenty runs and hides the pagination lookahead", () => {
  const runs: CollectionRun[] = Array.from({ length: 21 }, (_, id) => ({
    id,
    source: "dvf",
    status: "failed",
    manifest_run: "run-" + id,
    completed_files: 1,
    total_files: 3,
    requested_at: "2026-01-03T08:00:00Z",
    requested_by: "admin",
    snapshot_day: "2026-01-03",
    started_at: null,
    finished_at: null,
    retried: false,
    retry_of: null,
    failure: null,
  }));

  const markup = renderToStaticMarkup(
    <RunTable
      server={server}
      runs={runs}
      canRequest
      onRetry={() => {}}
      onManifest={() => {}}
    />,
  );

  expect(markup).toContain("#19 dvf");
  expect(markup).not.toContain("#20 dvf");
  expect(markup).toContain("1/3");
  expect(markup).toContain("Relancer");
  expect(markup).toContain("Manifeste");
});

test("shows manifest provenance and distinguishes zero mutations from missing counts", () => {
  const manifest = renderToStaticMarkup(
    <ManifestTable
      server={server}
      items={[
        {
          source: "dvf",
          key: "dvf/2025.csv",
          title: "Ventes",
          status: "skipped",
          run: "r1",
          run_at: "2026-01-03T08:00:00Z",
        },
      ]}
    />,
  );

  expect(manifest).toContain("dvf/2025.csv");
  expect(manifest).toContain("Déjà présent");

  const rejections = renderToStaticMarkup(
    <RejectionTable
      server={server}
      items={[
        { dataset: "dvf", run: "r1", reason: "out_of_cog", mutations: 0 },
        { dataset: "dvf", run: "r1", reason: "not_a_sale", mutations: null },
      ]}
    />,
  );

  expect(rejections).toContain("Mutation hors vente");
  expect(rejections).toContain(">0</td>");
  expect(rejections).toContain(">Non renseigné</td>");
});
