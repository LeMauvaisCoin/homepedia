import {
  exportComparison,
  exportTerritories,
  type ThemeSummary,
} from "@homepedia/api-client";
import { Link, useNavigate } from "@tanstack/react-router";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { useAccount } from "@/auth";
import { copyLink } from "./copy-link";
import { normalizeCommuneQuery, type ExplorerSearch } from "@/explorer/search";
import { Sources } from "@/explorer/sources";
import { CheckIcon } from "@phosphor-icons/react/Check";
import { LinkIcon } from "@phosphor-icons/react/Link";
import { FileCsvIcon } from "@phosphor-icons/react/FileCsv";
import { DotsThreeIcon } from "@phosphor-icons/react/DotsThree";
import { BookmarkSimpleIcon } from "@phosphor-icons/react/BookmarkSimple";
import { ExportIcon } from "@phosphor-icons/react/Export";
import { DatabaseIcon } from "@phosphor-icons/react/Database";
import { GearIcon } from "@phosphor-icons/react/Gear";
import { QuestionIcon } from "@phosphor-icons/react/Question";
import { Input } from "./ui/input";
import { SavedSelections } from "./saved-selections";
import { Button } from "./ui/button";
import { ExplorerTour } from "./explorer-tour";
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuSub,
  DropdownMenuSubTrigger,
  DropdownMenuPortal,
  DropdownMenuSubContent,
} from "./ui/dropdown-menu";
import {
  Popover,
  PopoverAnchor,
  PopoverContent,
  PopoverTitle,
} from "./ui/popover";

function useExport(search: ExplorerSearch, period?: number) {
  const account = useAccount();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const pendingRequest = useRef<AbortController | null>(null);
  useEffect(() => () => pendingRequest.current?.abort(), []);
  const comparison = search.view === "compare";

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
      setMessage("Téléchargement lancé.");
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch {
      setMessage(
        "Le téléchargement a échoué. Vérifiez votre connexion et réessayez.",
      );
    } finally {
      setBusy(false);
    }
  }

  return { busy, message, download, clearMessage: () => setMessage("") };
}

const compactQuery = "(max-width: 36rem), (pointer: coarse)";

function subscribe(onChange: () => void) {
  const media = window.matchMedia(compactQuery);
  media.addEventListener("change", onChange);

  return () => media.removeEventListener("change", onChange);
}

function compactMenu() {
  return window.matchMedia(compactQuery).matches;
}

type Panel = "link" | "saved" | "sources" | "tour";

export function ExplorerActions({
  period,
  theme,
  search,
  profile = false,
  showList,
}: {
  search: ExplorerSearch;
  profile?: boolean;
  period?: number;
  theme?: ThemeSummary;
  showList?: () => void;
}) {
  const navigate = useNavigate();
  const account = useAccount();
  const comparison = search.view === "compare";
  const compact = useSyncExternalStore(subscribe, compactMenu);
  const trigger = useRef<HTMLButtonElement>(null);
  const submenu = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const [panel, setPanel] = useState<Panel>();
  const [copied, setCopied] = useState(false);
  const csv = useExport(search, period);

  function closePanel() {
    setPanel(undefined);
  }

  async function copy() {
    if (await copyLink(window.location.href)) {
      setCopied(true);
    } else {
      setOpen(false);
      setPanel("link");
    }
  }

  const reason =
    search.level !== "commune" ||
    search.theme !== "sales" ||
    (!comparison && search.sort === "metric")
      ? "Réservé aux ventes par commune, hors classement par indicateur."
      : comparison && search.compare.length < 2
        ? "Ajoutez au moins deux communes."
        : !account.configured
          ? "Connexion indisponible sur ce serveur."
          : !account.isSignedIn
            ? "Connectez-vous pour exporter."
            : undefined;

  const actions = (
    <>
      <DropdownMenuItem
        onSelect={(event) => {
          event.preventDefault();
          void copy();
        }}
      >
        {copied ? (
          <CheckIcon weight="bold" className="text-lagoon" />
        ) : (
          <LinkIcon />
        )}
        <span aria-live="polite">
          {copied ? "Lien copié" : "Copier le lien"}
        </span>
      </DropdownMenuItem>
      {!profile && (
        <DropdownMenuItem
          disabled={Boolean(reason) || csv.busy}
          aria-describedby={reason || csv.message ? "export-status" : undefined}
          onSelect={(event) => {
            event.preventDefault();
            void csv.download();
          }}
        >
          <FileCsvIcon />
          {csv.busy
            ? "Export en cours…"
            : comparison
              ? "Exporter la comparaison"
              : "Exporter en CSV"}
        </DropdownMenuItem>
      )}
      {!profile && (reason || csv.message) && (
        <p
          role="status"
          id="export-status"
          className="pb-2 pr-3 pl-10 text-xs leading-relaxed text-muted-foreground"
        >
          {reason || csv.message}
        </p>
      )}
    </>
  );

  return (
    <>
      <Popover
        open={panel === "link" || panel === "saved"}
        onOpenChange={(next) => {
          if (!next) closePanel();
        }}
      >
        <DropdownMenu
          open={open}
          onOpenChange={(next) => {
            setOpen(next);

            if (next) {
              setCopied(false);
              csv.clearMessage();
            }
          }}
        >
          <PopoverAnchor asChild>
            <DropdownMenuTrigger asChild>
              <Button
                ref={trigger}
                size="control"
                variant="ghost"
                id="explorer-more"
                aria-label="Plus d’options"
              >
                <DotsThreeIcon weight="bold" className="size-6" />
              </Button>
            </DropdownMenuTrigger>
          </PopoverAnchor>
          <DropdownMenuContent
            align="end"
            sideOffset={7}
            collisionPadding={10}
            className="w-62"
            aria-label="Options"
            onCloseAutoFocus={(event) => {
              if (panel) event.preventDefault();
            }}
          >
            {compact || profile ? (
              actions
            ) : (
              <DropdownMenuSub>
                <DropdownMenuSubTrigger
                  onPointerLeave={(event) => {
                    if (
                      event.relatedTarget instanceof Node &&
                      submenu.current?.contains(event.relatedTarget)
                    )
                      event.preventDefault();
                  }}
                >
                  <ExportIcon />
                  Partager et exporter
                </DropdownMenuSubTrigger>
                <DropdownMenuPortal>
                  <DropdownMenuSubContent
                    ref={submenu}
                    sideOffset={4}
                    alignOffset={-6}
                    collisionPadding={10}
                    className="w-64"
                    aria-label="Partager et exporter"
                  >
                    {actions}
                  </DropdownMenuSubContent>
                </DropdownMenuPortal>
              </DropdownMenuSub>
            )}
            {!profile && account.isSignedIn && (
              <DropdownMenuItem onSelect={() => setPanel("saved")}>
                <BookmarkSimpleIcon />
                Mes sauvegardes
              </DropdownMenuItem>
            )}
            <DropdownMenuSeparator />
            {theme && (
              <DropdownMenuItem onSelect={() => setPanel("sources")}>
                <DatabaseIcon />
                Sources et méthodes
              </DropdownMenuItem>
            )}
            {showList && !comparison && (
              <DropdownMenuItem
                onSelect={() => {
                  showList();
                  setPanel("tour");
                }}
              >
                <QuestionIcon />
                Visite guidée
              </DropdownMenuItem>
            )}
            {account.isAdmin && (
              <>
                <DropdownMenuSeparator />
                <DropdownMenuItem asChild>
                  <Link to="/admin/collecte">
                    <GearIcon />
                    Administration
                  </Link>
                </DropdownMenuItem>
              </>
            )}
          </DropdownMenuContent>
        </DropdownMenu>
        <PopoverContent
          align="end"
          collisionPadding={12}
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            trigger.current?.focus();
          }}
        >
          {panel === "link" ? (
            <>
              <PopoverTitle>Copier le lien</PopoverTitle>
              <Input
                aria-label="Lien de la sélection"
                readOnly
                value={window.location.href}
                onFocus={(event) => event.target.select()}
              />
              <p className="text-xs text-body" role="status">
                Copiez le lien sélectionné pour partager vos filtres.
              </p>
            </>
          ) : (
            panel === "saved" && (
              <>
                <PopoverTitle>Mes sauvegardes</PopoverTitle>
                <SavedSelections
                  selection={{
                    ...search,
                    q: normalizeCommuneQuery(search.q),
                    period: period ?? search.period,
                  }}
                  onRestore={(selection) => {
                    closePanel();
                    void navigate({
                      to: "/",
                      search: {
                        ...selection,
                        q: normalizeCommuneQuery(selection.q),
                      },
                    });
                  }}
                />
              </>
            )
          )}
        </PopoverContent>
      </Popover>
      {theme && (
        <Sources
          theme={theme}
          open={panel === "sources"}
          onOpenChange={closePanel}
        />
      )}
      {panel === "tour" && <ExplorerTour onClose={closePanel} />}
    </>
  );
}
