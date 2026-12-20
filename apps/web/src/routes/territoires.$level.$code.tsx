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
    <>
      <Header search={search} />
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-8">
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
            })
          }
          onExplore={() =>
            void navigate({ to: "/", search: { ...search, view: "explore" } })
          }
        />
      </main>
    </>
  );
}
