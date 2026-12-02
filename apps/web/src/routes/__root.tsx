import type { QueryClient } from "@tanstack/react-query";
import {
  Link,
  Outlet,
  createRootRouteWithContext,
} from "@tanstack/react-router";
import { AccountButton, useAccount } from "../auth";
import { explorerSearchSchema } from "../explorer/search";

interface RouterContext {
  queryClient: QueryClient;
}

export const Route = createRootRouteWithContext<RouterContext>()({
  component: RootLayout,
});

function RootLayout() {
  const { isAdmin } = useAccount();

  return (
    <div className="atlas-shell">
      <header className="atlas-header">
        <Link to="/" search={explorerSearchSchema.parse({})}>
          Homepedia
        </Link>
        <div className="flex items-center gap-3">
          {isAdmin && <Link to="/admin/collecte">Administration</Link>}
          <AccountButton />
        </div>
      </header>
      <main>
        <Outlet />
      </main>
    </div>
  );
}
