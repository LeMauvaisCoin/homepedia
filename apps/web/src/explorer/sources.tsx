import type { ThemeSummary } from "@homepedia/api-client";
import { ratios } from "./metrics";
import { InfoIcon } from "@phosphor-icons/react/Info";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetDescription,
  SheetTrigger,
} from "@/components/ui/sheet";
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";

type Method = Pick<
  ThemeSummary,
  "theme" | "publication" | "indicators" | "method" | "limits"
>;

const date = new Intl.DateTimeFormat("fr-FR", { dateStyle: "long" });

export function Sources({ theme }: { theme: Method }) {
  const { publication, indicators } = theme;
  const calculated = ratios(theme.theme, undefined);

  const sources = new Map(
    indicators.map(({ source }) => [source.code, source]),
  );

  return (
    <Sheet>
      <SheetTrigger asChild>
        <Button variant="ghost" size="action" aria-label="Sources et méthodes">
          <InfoIcon weight="duotone" />
          <span className="hidden sm:inline">Sources</span>
        </Button>
      </SheetTrigger>
      <SheetContent className="overflow-y-auto">
        <SheetHeader>
          <SheetTitle>Sources et méthodes</SheetTitle>
          <SheetDescription>
            {publication
              ? "Publication du " +
                date.format(new Date(publication.published_at)) +
                " · Géographie " +
                publication.geography_version
              : "Aucune publication active"}
          </SheetDescription>
        </SheetHeader>
        <div className="space-y-5 px-4 pb-8 leading-relaxed">
          {[...sources.values()].map((source) => (
            <section key={source.code}>
              <h3 className="font-semibold">
                <a
                  href={source.homepage_url}
                  target="_blank"
                  rel="noreferrer"
                  className="underline underline-offset-4"
                >
                  {source.name}
                </a>
              </h3>
              <p>
                {source.publisher} · {source.license}
              </p>
              {publication?.datasets
                .filter((item) => item.source_code === source.code)
                .map((item) => (
                  <p className="text-muted-foreground" key={item.version}>
                    Version {item.version} · Collecte du{" "}
                    {date.format(new Date(item.collected_at))}
                  </p>
                ))}
            </section>
          ))}
          <section>
            <h3 className="font-semibold">Méthode de calcul</h3>
            <p>{theme.method}</p>
            {calculated.length > 0 && (
              <p className="mt-2">
                {theme.theme === "crime"
                  ? "Les taux rapportent chaque effectif à 1 000 habitants, sauf les cambriolages, rapportés à 1 000 logements."
                  : "Pour chaque part, on divise l’effectif de la catégorie par l’effectif de référence puis on multiplie le résultat par 100."}{" "}
                Si une valeur manque ou si le dénominateur est nul, le résultat
                reste indisponible.
              </p>
            )}
          </section>
          <section>
            <h3 className="font-semibold">Limites de lecture</h3>
            <p>{theme.limits}</p>
          </section>
          <Accordion type="multiple">
            {indicators.map((item) => (
              <AccordionItem value={item.code} key={item.code}>
                <AccordionTrigger>{item.label}</AccordionTrigger>
                <AccordionContent>
                  {item.definition} {item.unit && "(" + item.unit + ")"}
                </AccordionContent>
              </AccordionItem>
            ))}
          </Accordion>
        </div>
      </SheetContent>
    </Sheet>
  );
}
