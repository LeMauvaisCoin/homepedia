import { ArrowLeftIcon } from "@phosphor-icons/react/ArrowLeft";
import { ArrowRightIcon } from "@phosphor-icons/react/ArrowRight";
import { ScalesIcon } from "@phosphor-icons/react/Scales";
import { DatabaseIcon } from "@phosphor-icons/react/Database";
import { ExportIcon } from "@phosphor-icons/react/Export";
import { MapTrifoldIcon } from "@phosphor-icons/react/MapTrifold";
import { MapPinAreaIcon } from "@phosphor-icons/react/MapPinArea";

import { SlidersHorizontalIcon } from "@phosphor-icons/react/SlidersHorizontal";
import { XIcon } from "@phosphor-icons/react/X";
import type { PopoverContentProps } from "@reactour/tour";
import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Button } from "./ui/button";
import { Card, CardContent } from "./ui/card";
import { Progress } from "./ui/progress";

const Tour = lazy(() => import("@reactour/tour"));

const steps = [
  {
    selector: "#explorer-search",
    icon: MapPinAreaIcon,
    title: "Choisir un territoire",
    content:
      "Recherchez un nom, un code INSEE ou un code postal. Le menu à droite permet de passer des communes aux départements ou aux régions.",
  },
  {
    selector: "#explorer-theme",
    icon: SlidersHorizontalIcon,
    title: "Changer de thème",
    content:
      "Ouvrez le titre pour choisir un thème. Les années et les filtres disponibles dépendent du thème et du niveau géographique.",
  },
  {
    selector: "#explorer-map",
    icon: MapTrifoldIcon,
    title: "Lire la carte",
    content:
      "Chaque repère correspond à un territoire de la liste. Sélectionnez-le pour déplier sa ligne, puis ouvrez sa fiche ou ajoutez-le à la comparaison.",
  },
  {
    selector: "#explorer-comparison",
    icon: ScalesIcon,
    title: "Comparer des territoires",
    content:
      "Ajoutez deux à quatre territoires du même niveau, puis ouvrez le comparateur pour voir leurs chiffres côte à côte.",
  },
  {
    selector: "#explorer-more",
    icon: DatabaseIcon,
    title: "Consulter la source",
    content:
      "Dans ce menu, ouvrez « Sources et méthodes » pour retrouver l’origine des données et le calcul des indicateurs.",
  },
  {
    selector: "#explorer-more",
    icon: ExportIcon,
    title: "Partager la sélection",
    content:
      "Choisissez « Copier le lien » pour partager vos filtres. Avec un compte, vous pouvez aussi exporter les ventes par commune en CSV.",
  },
];

function GuideCard({
  currentStep,
  setCurrentStep,
  setIsOpen,
}: PopoverContentProps) {
  const next = useRef<HTMLButtonElement>(null);
  const step = steps[currentStep];
  const last = currentStep === steps.length - 1;
  useEffect(() => {
    if (step) next.current?.focus({ preventScroll: true });
  }, [step]);

  if (!step) return null;
  const Icon = step.icon;

  return (
    <Card role="dialog" aria-modal="true" aria-labelledby="guide-title">
      <CardContent>
        <div className="flex flex-col gap-4">
          <div className="flex items-center gap-3">
            <div className="grid size-12 place-items-center rounded-2xl bg-atlas-soft text-atlas">
              <Icon weight="duotone" className="size-7" />
            </div>
            <div className="flex flex-1 flex-col gap-1.5">
              <span className="text-xs font-semibold text-body tabular-nums">
                Étape {currentStep + 1} sur {steps.length}
              </span>
              <Progress
                aria-label="Progression de la visite"
                value={((currentStep + 1) * 100) / steps.length}
              />
            </div>
            <Button
              size="control"
              variant="ghost"
              aria-label="Fermer la visite"
              onClick={() => setIsOpen(false)}
            >
              <XIcon />
            </Button>
          </div>
          <div className="space-y-1.5" aria-live="polite">
            <h2
              id="guide-title"
              className="text-xl font-bold tracking-tight text-balance"
            >
              {step.title}
            </h2>
            <p className="leading-relaxed text-pretty text-body">
              {step.content}
            </p>
          </div>
          <div className="flex items-center justify-between">
            {currentStep === 0 ? (
              <Button
                variant="ghost"
                size="action"
                onClick={() => setIsOpen(false)}
              >
                Passer
              </Button>
            ) : (
              <Button
                variant="ghost"
                size="action"
                onClick={() => setCurrentStep(currentStep - 1)}
              >
                <ArrowLeftIcon />
                Précédent
              </Button>
            )}
            <Button
              ref={next}
              variant="atlas"
              size="action"
              onClick={() =>
                last ? setIsOpen(false) : setCurrentStep(currentStep + 1)
              }
            >
              {last ? "Terminer" : "Suivant"}
              <ArrowRightIcon weight="bold" />
            </Button>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

export function ExplorerTour({ onClose }: { onClose: () => void }) {
  const [step, setStep] = useState(0);
  const [disabled, setDisabled] = useState(false);

  return createPortal(
    <Suspense fallback={null}>
      <Tour
        isOpen
        setIsOpen={onClose}
        currentStep={step}
        setCurrentStep={setStep}
        disabledActions={disabled}
        setDisabledActions={setDisabled}
        steps={steps.map((item) =>
          item.selector === "#explorer-comparison" &&
          !document.getElementById("explorer-comparison")
            ? { ...item, selector: "#explorer-results" }
            : item,
        )}
        ContentComponent={GuideCard}
        disableInteraction
        scrollSmooth={false}
        beforeClose={() => document.getElementById("explorer-more")?.focus()}
        className="w-84! max-w-11/12! rounded-xl! p-0! shadow-2xl! transition-none!"
        maskClassName="text-primary/65!"
        styles={{ maskArea: (base) => ({ ...base, rx: 14, ry: 14 }) }}
        padding={{ mask: 6, popover: 18 }}
        position={({
          windowWidth,
          windowHeight,
          width,
          height,
          left,
          right,
          bottom,
          top,
        }) => {
          const margin = 12;

          const x = Math.max(
            margin,
            Math.min(windowWidth - width - margin, (left + right - width) / 2),
          );

          if (bottom + height + margin <= windowHeight) return [x, bottom];

          if (left >= width + margin)
            return [left - width, (windowHeight - height) / 2];

          if (top >= height + margin) return [x, top - height];

          return "center";
        }}
      />
    </Suspense>,
    document.body,
  );
}
