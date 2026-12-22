import { useQuery } from "@tanstack/react-query";
import { themesOptions } from "@/explorer/api";
import { createFileRoute, Link } from "@tanstack/react-router";
import { Button } from "@/components/ui/button";
import { Header } from "@/explorer/header";
import Profile from "@/explorer/profile";
import {
  explorerSearchSchema,
  levelSchema,
  toggleComparison,
} from "@/explorer/search";

export const Route = createFileRoute("/territoires/$level/$code")({
  validateSearch: explorerSearchSchema,
  component: TerritoryPage,
});

function TerritoryPage() {
  const { level, code } = Route.useParams();
  const navigate = Route.useNavigate();
  const incoming = Route.useSearch();
  const catalogue = useQuery(themesOptions());
  const parsed = levelSchema.safeParse(level);

  const search = explorerSearchSchema.parse({
    ...incoming,
    level,
    compare: incoming.level === level ? incoming.compare : [],
    selected: code,
  });

  if (!parsed.success || !search.selected)
    return (
      <main className="p-8">
        Territoire inconnu.{" "}
        <Button asChild variant="link">
          <Link to="/" search={explorerSearchSchema.parse({})}>
            Explorer la carte
          </Link>
        </Button>
      </main>
    );

  return (
    <div className="min-h-dvh bg-paper">
      <Header
        search={search}
        profile
        theme={catalogue.data?.items.find(
          (item) => item.theme === search.theme,
        )}
        onExplore={() =>
          void navigate({ to: "/", search: { ...search, view: "explore" } })
        }
      />
      <main className="mx-auto max-w-7xl px-3 py-4 sm:px-8 sm:py-6">
        <Profile
          key={level + code}
          search={search}
          code={code}
          onToggle={(value) =>
            void navigate({
              search: {
                ...search,
                compare: toggleComparison(search.compare, value),
              },
              replace: true,
              resetScroll: false,
            })
          }
        />
      </main>
    </div>
  );
}
