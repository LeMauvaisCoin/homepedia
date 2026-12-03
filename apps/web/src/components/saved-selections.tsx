import {
  createSavedSelection,
  deleteSavedSelection,
  listSavedSelections,
} from "@homepedia/api-client";
import {
  QueryClient,
  QueryClientProvider,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { useEffect, useId, useState, type FormEvent } from "react";
import { useAccount } from "../auth";
import { explorerSearchSchema, type ExplorerSearch } from "../explorer/search";
import { Button } from "./ui/button";
import { Input } from "./ui/input";

interface SavedSelectionsProps {
  selection: ExplorerSearch;
  onRestore: (selection: ExplorerSearch) => void;
}

const savedSelectionsKey = ["saved-selections"];

const pageSize = 10;

const sessionExpiredMessage =
  "Votre session a expiré. Reconnectez-vous pour accéder à vos sauvegardes.";

export function SavedSelections(props: SavedSelectionsProps) {
  const { isSignedIn, sessionId } = useAccount();

  if (!isSignedIn || !sessionId) return null;

  return <PrivateSavedSelections key={sessionId} {...props} />;
}

function PrivateSavedSelections(props: SavedSelectionsProps) {
  const [queryClient] = useState(() => new QueryClient());
  const [open, setOpen] = useState(false);
  const [expired, setExpired] = useState(false);
  const panelId = useId();

  useEffect(() => () => queryClient.clear(), [queryClient]);
  useEffect(() => {
    if (expired) queryClient.clear();
  }, [expired, queryClient]);

  return (
    <div>
      <Button
        type="button"
        variant="outline"
        aria-expanded={open}
        aria-controls={open ? panelId : undefined}
        onClick={() => setOpen(!open)}
      >
        Mes sauvegardes
      </Button>
      {open && (
        <div id={panelId} className="mt-3">
          {expired ? (
            <p className="text-destructive text-sm" role="alert">
              {sessionExpiredMessage}
            </p>
          ) : (
            <QueryClientProvider client={queryClient}>
              <SavedSelectionsPanel
                {...props}
                onExpired={() => setExpired(true)}
              />
            </QueryClientProvider>
          )}
        </div>
      )}
    </div>
  );
}

interface SavedSelectionsPanelProps extends SavedSelectionsProps {
  onExpired: () => void;
}

function SavedSelectionsPanel({
  selection,
  onRestore,
  onExpired,
}: SavedSelectionsPanelProps) {
  const { getToken } = useAccount();
  const client = useQueryClient();
  const [name, setName] = useState("");
  const [offset, setOffset] = useState(0);
  const inputId = useId();

  async function requireToken() {
    const token = await getToken();

    if (!token) rejectExpiredSession();

    return token;
  }

  function rejectExpiredSession(): never {
    onExpired();
    throw new Error(sessionExpiredMessage);
  }

  const saved = useQuery({
    queryKey: [...savedSelectionsKey, offset],
    queryFn: async ({ signal }) => {
      const result = await listSavedSelections({
        auth: await requireToken(),
        cache: "no-store",
        query: { limit: pageSize, offset },
        signal,
      });

      if (result.data) return result.data;

      if (result.response?.status === 401) rejectExpiredSession();
      throw new Error("Impossible de charger vos sauvegardes.");
    },
    retry: false,
  });

  const create = useMutation({
    mutationFn: async () => {
      const result = await createSavedSelection({
        auth: await requireToken(),
        body: { name: name.trim(), selection },
        cache: "no-store",
      });

      if (result.response?.status === 401) rejectExpiredSession();

      if (!result.data)
        throw new Error("Impossible de sauvegarder cette sélection.");
    },
    onSuccess: async () => {
      setName("");
      setOffset(0);
      await client.invalidateQueries({ queryKey: savedSelectionsKey });
    },
  });

  const remove = useMutation({
    mutationFn: async (id: string) => {
      const result = await deleteSavedSelection({
        auth: await requireToken(),
        cache: "no-store",
        path: { selection_id: id },
      });

      if (result.response?.status === 401) rejectExpiredSession();

      if (!result.response?.ok && result.response?.status !== 404) {
        throw new Error("Impossible de supprimer cette sauvegarde.");
      }
    },
    onSuccess: async () => {
      if (saved.data?.items.length === 1 && offset > 0)
        setOffset(offset - pageSize);
      await client.invalidateQueries({ queryKey: savedSelectionsKey });
    },
  });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (name.trim()) create.mutate();
  }

  const error = create.error ?? remove.error ?? saved.error;

  return (
    <div className="flex flex-col gap-3">
      <form className="flex flex-wrap items-end gap-2" onSubmit={submit}>
        <div className="grid gap-1">
          <label htmlFor={inputId} className="text-sm font-medium">
            Nom de la sauvegarde
          </label>
          <Input
            id={inputId}
            maxLength={100}
            required
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </div>
        <Button type="submit" disabled={!name.trim() || create.isPending}>
          {selection.view === "compare"
            ? "Sauvegarder la comparaison"
            : "Sauvegarder la recherche"}
        </Button>
      </form>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error.message}
        </p>
      )}
      {saved.isPending && (
        <p role="status" className="text-sm">
          Chargement des sauvegardes…
        </p>
      )}
      {!saved.isError && saved.data && (
        <>
          {saved.data.items.length === 0 && (
            <p className="text-sm text-muted-foreground">Aucune sauvegarde.</p>
          )}
          <ul className="flex flex-col gap-1">
            {saved.data.items.map((item) => (
              <li key={item.id} className="flex flex-wrap items-center gap-2">
                <Button
                  className="max-w-full"
                  type="button"
                  variant="ghost"
                  onClick={() =>
                    onRestore(explorerSearchSchema.parse(item.selection))
                  }
                >
                  <span className="truncate">{item.name}</span>
                </Button>
                <Button
                  aria-label={`Supprimer « ${item.name} »`}
                  type="button"
                  variant="ghost"
                  disabled={remove.isPending}
                  onClick={() => remove.mutate(item.id)}
                >
                  Supprimer
                </Button>
              </li>
            ))}
          </ul>
          {(offset > 0 || offset + pageSize < saved.data.total) && (
            <div className="flex gap-2">
              <Button
                type="button"
                variant="outline"
                disabled={offset === 0}
                onClick={() => setOffset(offset - pageSize)}
              >
                Précédent
              </Button>
              <Button
                type="button"
                variant="outline"
                disabled={offset + pageSize >= saved.data.total}
                onClick={() => setOffset(offset + pageSize)}
              >
                Suivant
              </Button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
