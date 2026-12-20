import { exportComparison, exportTerritories } from "@homepedia/api-client";
import { getRouteApi } from "@tanstack/react-router";
import { useEffect, useRef, useState } from "react";
import { useAccount } from "@/auth";
import { normalizeCommuneQuery } from "@/explorer/search";

import { CheckIcon } from "@phosphor-icons/react/Check";
import { LinkIcon } from "@phosphor-icons/react/Link";
import { FileCsvIcon } from "@phosphor-icons/react/FileCsv";
import { DownloadSimpleIcon } from "@phosphor-icons/react/DownloadSimple";
import { Separator } from "./ui/separator";
import { Input } from "./ui/input";
import { SavedSelections } from "./saved-selections";
import { Button } from "./ui/button";

const explorer = getRouteApi("/");

function ShareLink() {
  const [status, setStatus] = useState<"ready" | "copied" | "manual">("ready");
  const input = useRef<HTMLInputElement>(null);
  const url = window.location.href;
  useEffect(() => {
    if (status === "manual") input.current?.select();

    if (status !== "copied") return undefined;
    const timeout = window.setTimeout(() => setStatus("ready"), 2200);

    return () => window.clearTimeout(timeout);
  }, [status]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(url);
      setStatus("copied");
    } catch {
      setStatus("manual");
    }
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center gap-3">
        <div className="grid size-11 shrink-0 place-items-center rounded-2xl bg-atlas-soft text-atlas">
          <LinkIcon weight="duotone" className="size-6" />
        </div>
        <div>
          <h2 className="font-semibold">Partager la sélection</h2>
          <p className="text-xs leading-relaxed text-body">
            Le lien conserve vos filtres.
          </p>
        </div>
      </div>
      {status === "manual" ? (
        <div className="space-y-2">
          <Input
            ref={input}
            aria-label="Lien de la sélection"
            readOnly
            value={url}
            onFocus={(event) => event.target.select()}
          />
          <p className="text-xs text-body" role="status">
            Copiez le lien sélectionné pour le partager.
          </p>
        </div>
      ) : (
        <Button size="action" onClick={() => void copy()} aria-live="polite">
          {status === "copied" ? (
            <>
              <CheckIcon />
              Lien copié
            </>
          ) : (
            "Copier le lien"
          )}
        </Button>
      )}
    </div>
  );
}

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
              sort: search.sort === "metric" ? "name" : search.sort,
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
        ? "lemauvaiscoin-comparaison.csv"
        : "lemauvaiscoin-communes.csv";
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
    <div>
      <Button
        variant="outline"
        size="action"
        className="w-full"
        type="button"
        disabled={busy || (comparison && search.compare.length < 2)}
        onClick={() => {
          void download();
        }}
      >
        <DownloadSimpleIcon />
        {busy ? "Export en cours…" : label}
      </Button>
      {message && (
        <p className="mt-2 text-xs text-body" role="status">
          {message}
        </p>
      )}
    </div>
  );
}

export function ExplorerActions({ period }: { period?: number | null }) {
  const search = explorer.useSearch();
  const navigate = explorer.useNavigate();
  const account = useAccount();

  const available =
    search.level === "commune" &&
    search.theme === "sales" &&
    (search.sort !== "metric" || search.view === "compare");

  const details =
    search.view === "compare"
      ? search.compare.length + " communes"
      : [search.property, search.sale, period].filter(Boolean).join(" · ");

  return (
    <>
      <ShareLink key={window.location.href} />
      <Separator />
      <div className="flex flex-col gap-3">
        <div className="flex items-start gap-3">
          <div className="grid size-11 shrink-0 place-items-center rounded-2xl bg-lagoon-soft text-lagoon">
            <FileCsvIcon weight="duotone" className="size-6" />
          </div>
          <div className="space-y-1">
            <h2 className="font-semibold">Exporter en CSV</h2>
            <p className="text-xs leading-relaxed text-body">
              {!available
                ? "Disponible pour les ventes par commune, hors classement par indicateur."
                : !account.configured
                  ? "L’export nécessite un compte. La connexion est désactivée ici."
                  : !account.isSignedIn
                    ? "Connectez-vous pour télécharger les ventes par commune."
                    : search.view === "compare" && search.compare.length < 2
                      ? "Ajoutez au moins deux communes."
                      : details}
            </p>
          </div>
        </div>
        {available && account.isSignedIn && (
          <ExportButton key={account.sessionId} period={period} />
        )}
      </div>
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
    </>
  );
}
