import { exportComparison, exportTerritories } from "@homepedia/api-client";
import { getRouteApi } from "@tanstack/react-router";
import { useEffect, useRef, useState } from "react";
import { useAccount } from "@/auth";
import { normalizeCommuneQuery } from "@/explorer/search";
import { ExplorerTour } from "./explorer-tour";
import { SavedSelections } from "./saved-selections";
import { Button } from "./ui/button";

const explorer = getRouteApi("/");

function ExportButton({ period }: { period?: number | null }) {
  const search = explorer.useSearch();
  const account = useAccount();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const pendingRequest = useRef<AbortController | null>(null);
  useEffect(() => () => pendingRequest.current?.abort(), []);
  const comparison = search.view === "compare";
  const label = comparison ? "Exporter la comparaison" : "Exporter en CSV";

  async function download() {
    const request = new AbortController();
    pendingRequest.current?.abort();
    pendingRequest.current = request;
    setBusy(true);
    setMessage("");

    try {
      const token = await account.getToken();

      if (request.signal.aborted) return;

      if (!token) {
        setMessage(
          account.configured
            ? "Connectez-vous pour télécharger votre sélection."
            : "L’export nécessite un compte. La connexion est désactivée dans cet environnement.",
        );

        return;
      }

      const filters = {
        year: period ?? search.period,
        dwelling_type: search.property,
        sale_type: search.sale,
      };

      const options = {
        auth: token,
        parseAs: "text" as const,
        signal: request.signal,
      };

      const result = comparison
        ? await exportComparison({
            ...options,
            query: { ...filters, codes: search.compare },
          })
        : await exportTerritories({
            ...options,
            query: {
              ...filters,
              q: normalizeCommuneQuery(search.q),
              department_code: search.department,
              sort: search.sort,
              order: search.order,
            },
          });

      if (request.signal.aborted) return;

      if (result.data === undefined || !result.response?.ok) {
        const status = result.response?.status;
        setMessage(
          status === 413
            ? "Précisez vos filtres pour réduire le nombre de communes."
            : status === 401
              ? "Votre session a expiré. Reconnectez-vous pour exporter."
              : "Le téléchargement a échoué. Réessayez dans un instant.",
        );

        return;
      }

      const url = URL.createObjectURL(
        new Blob([result.data], { type: "text/csv;charset=utf-8" }),
      );

      const link = document.createElement("a");
      link.href = url;
      link.download = comparison
        ? "homepedia-comparaison.csv"
        : "homepedia-communes.csv";
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch {
      setMessage(
        "Le téléchargement a échoué. Vérifiez votre connexion et réessayez.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div id="explorer-export">
      <Button
        variant="outline"
        type="button"
        disabled={busy || (comparison && search.compare.length < 2)}
        onClick={() => {
          void download();
        }}
      >
        {busy ? "Export en cours…" : label}
      </Button>
      <p role="status">{message}</p>
    </div>
  );
}

export function ExplorerActions({ period }: { period?: number | null }) {
  const search = explorer.useSearch();
  const navigate = explorer.useNavigate();
  const account = useAccount();

  return (
    <div className="flex flex-wrap items-start gap-2">
      <SavedSelections
        selection={{
          ...search,
          q: normalizeCommuneQuery(search.q),
          period: period ?? search.period,
        }}
        onRestore={(selection) => {
          void navigate({
            search: { ...selection, q: normalizeCommuneQuery(selection.q) },
          });
        }}
      />
      <ExportButton key={account.sessionId ?? "visitor"} period={period} />
      <ExplorerTour />
    </div>
  );
}
