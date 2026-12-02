import { createFileRoute, Link } from "@tanstack/react-router";
import { explorerSearchSchema } from "@/explorer/search";
import { useAccount } from "@/auth";
import { CollectionDashboard } from "@/admin/collection-dashboard";

export const Route = createFileRoute("/admin/collecte")({
  component: CollectionPage,
});

function CollectionPage() {
  const account = useAccount();

  if (!account.isLoaded)
    return <p role="status">Vérification de la session…</p>;

  if (!account.isSignedIn || !account.isAdmin || !account.sessionId) {
    return (
      <section className="flex flex-col items-start gap-4">
        <h2 className="text-2xl font-semibold">Administration des collectes</h2>
        <p>Cette page est réservée aux administrateurs.</p>
        <Link to="/" search={explorerSearchSchema.parse({})}>
          Revenir à l’exploration
        </Link>
      </section>
    );
  }

  return (
    <CollectionDashboard key={account.sessionId} getToken={account.getToken} />
  );
}
