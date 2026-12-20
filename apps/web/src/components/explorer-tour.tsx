import { ArrowLeftIcon } from "@phosphor-icons/react/ArrowLeft";
import { ArrowRightIcon } from "@phosphor-icons/react/ArrowRight";
import { ColumnsIcon } from "@phosphor-icons/react/Columns";
import { DatabaseIcon } from "@phosphor-icons/react/Database";
import { ExportIcon } from "@phosphor-icons/react/Export";
import { MapTrifoldIcon } from "@phosphor-icons/react/MapTrifold";
import { MapPinAreaIcon } from "@phosphor-icons/react/MapPinArea";
import { QuestionIcon } from "@phosphor-icons/react/Question";
import { XIcon } from "@phosphor-icons/react/X";
import type { PopoverContentProps } from "@reactour/tour";
import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Button } from "./ui/button";
import { Card, CardContent } from "./ui/card";
import { Progress } from "./ui/progress";
import { Tooltip, TooltipContent, TooltipTrigger } from "./ui/tooltip";

const Tour = lazy(() => import("@reactour/tour"));

const steps = [
  {
    selector: "#explorer-search",
    icon: MapPinAreaIcon,
    title: "Choisir un territoire",
    content:
      "Recherchez un nom ou un code INSEE. Le menu à droite permet de passer des communes aux départements ou aux régions.",
  },
  {
    selector: "#explorer-map",
    icon: MapTrifoldIcon,
    title: "Lire la carte",
    content:
      "Chaque repère correspond à un territoire de la liste. Sélectionnez-le pour ouvrir sa fiche et explorer ses indicateurs.",
  },
  {
    selector: "#explorer-comparison",
    icon: ColumnsIcon,
    title: "Comparer des territoires",
    content:
      "Ajoutez deux à quatre territoires du même niveau, puis ouvrez le comparateur pour voir leurs chiffres côte à côte.",
  },
  {
    selector: "#explorer-source",
    icon: DatabaseIcon,
    title: "Consulter la source",
    content:
      "Retrouvez l’origine des données, leur année de publication et le mode de calcul de chaque indicateur.",
  },
  {
    selector: "#explorer-export",
    icon: ExportIcon,
    title: "Partager la sélection",
    content:
      "Copiez le lien pour partager vos filtres. Avec un compte, vous pouvez aussi exporter les ventes par commune en CSV.",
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

export function ExplorerTour() {
  const trigger = useRef<HTMLButtonElement>(null);
  const [open, setOpen] = useState(false);
  const [step, setStep] = useState(0);
  const [disabled, setDisabled] = useState(false);

  return (
    <>
      <Tooltip>
        <TooltipTrigger asChild>
          <Button
            ref={trigger}
            variant="ghost"
            size="control"
            aria-label="Visite guidée"
            onClick={() => {
              setStep(0);
              setOpen(true);
            }}
          >
            <QuestionIcon className="size-5" weight="duotone" />
          </Button>
        </TooltipTrigger>
        <TooltipContent>Visite guidée</TooltipContent>
      </Tooltip>
      {open &&
        createPortal(
          <Suspense fallback={null}>
            <Tour
              isOpen={open}
              setIsOpen={setOpen}
              currentStep={step}
              setCurrentStep={setStep}
              disabledActions={disabled}
              setDisabledActions={setDisabled}
              steps={steps}
              ContentComponent={GuideCard}
              disableInteraction
              scrollSmooth={false}
              beforeClose={() => trigger.current?.focus()}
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
                  Math.min(
                    windowWidth - width - margin,
                    (left + right - width) / 2,
                  ),
                );

                if (bottom + height + margin <= windowHeight)
                  return [x, bottom];

                if (left >= width + margin)
                  return [left - width, (windowHeight - height) / 2];

                if (top >= height + margin) return [x, top - height];

                return "center";
              }}
            />
          </Suspense>,
          document.body,
        )}
    </>
  );
}
