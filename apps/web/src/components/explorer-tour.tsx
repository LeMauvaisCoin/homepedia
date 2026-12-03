import { driver, type DriveStep, type Driver } from "driver.js";
import "driver.js/dist/driver.css";
import { useEffect, useRef } from "react";
import { Button } from "./ui/button";

const steps: DriveStep[] = [
  {
    element: "#explorer-search",
    popover: {
      title: "Choisir une commune",
      description:
        "Saisissez son nom ou son code INSEE. Les filtres sont conservés dans le lien de la page.",
    },
  },
  {
    element: "#explorer-map",
    popover: {
      title: "Lire la carte",
      description:
        "La carte situe les communes de la page. Sélectionnez une commune sur la carte ou dans le tableau pour la retrouver dans les deux vues.",
    },
  },
  {
    element: "#explorer-comparison",
    popover: {
      title: "Comparer des communes",
      description:
        "Ajoutez deux à quatre communes, puis choisissez une année et un type de logement pour comparer les ventes.",
    },
  },
  {
    element: "#explorer-source",
    popover: {
      title: "Consulter la source",
      description:
        "Retrouvez la provenance des indicateurs, leur méthode de calcul et les seuils de publication.",
    },
  },
  {
    element: "#explorer-export",
    popover: {
      title: "Exporter la sélection",
      description:
        "Connectez-vous pour télécharger un CSV des communes filtrées ou de votre comparaison.",
    },
  },
];

export function ExplorerTour() {
  const active = useRef<Driver | null>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  useEffect(() => () => active.current?.destroy(), []);

  function start() {
    active.current?.destroy();

    const tour = driver({
      steps,
      animate: !window.matchMedia("(prefers-reduced-motion: reduce)").matches,
      overlayOpacity: 0.55,
      stageRadius: 8,
      showProgress: true,
      progressText: "{{current}} sur {{total}}",
      waitForElement: 500,
      skipMissingElement: true,
      nextBtnText: "Suivant",
      prevBtnText: "Précédent",
      doneBtnText: "Terminer",
      closeBtnLabel: "Fermer la visite",
      onDestroyed: () => {
        trigger.current?.focus();
      },
    });

    active.current = tour;
    tour.drive();
  }

  return (
    <Button ref={trigger} variant="ghost" onClick={start}>
      Visite guidée
    </Button>
  );
}
