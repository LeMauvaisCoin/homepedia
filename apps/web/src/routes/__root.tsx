import { TooltipProvider } from "@/components/ui/tooltip";
import type { QueryClient } from "@tanstack/react-query";
import {
  Link,
  Outlet,
  createRootRouteWithContext,
  useRouterState,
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

  const pathname = useRouterState({
    select: (state) => state.location.pathname,
  });

  if (!pathname.startsWith("/admin")) {
    return (
      <TooltipProvider skipDelayDuration={300}>
        <Outlet />
      </TooltipProvider>
    );
  }

  return (
    <div className="mx-auto min-h-svh max-w-7xl px-4">
      <header className="flex min-h-16 flex-wrap items-center justify-between gap-3 border-b py-2">
        <Link to="/" search={explorerSearchSchema.parse({})}>
          lemauvaiscoin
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
