import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { Territory, ThemeObservation } from "@homepedia/api-client";
import { Button } from "@/components/ui/button";
import { ButtonGroup } from "@/components/ui/button-group";
import {
  Tooltip,
  TooltipTrigger,
  TooltipContent,
} from "@/components/ui/tooltip";
import {
  TerritoryLayers,
  addBadges,
  featureCode,
  useMapHover,
  panelInset,
  territoryLayerIds,
} from "./territory-layers";
import type { ExplorerSearch } from "./search";
import { CrosshairIcon } from "@phosphor-icons/react/Crosshair";
import { MinusIcon } from "@phosphor-icons/react/Minus";
import { PlusIcon } from "@phosphor-icons/react/Plus";

import type { StyleSpecification } from "maplibre-gl";
import MapLibre, { Layer, Source, type MapRef } from "react-map-gl/maplibre";
import "maplibre-gl/dist/maplibre-gl.css";
import geography from "./europe.geojson?url";

export interface MapProps {
  territories: Territory[];
  observations: ReadonlyMap<string, ThemeObservation>;
  selected?: Territory;
  theme: ExplorerSearch["theme"];
  onSelect: (code: string) => void;
  floating: boolean;
  hovered?: string;
  onHover?: (code: string | undefined) => void;
}

const captions = [
  ["ESPAGNE", -1.1, 41.6],
  ["ITALIE", 10.45, 44.4],
  ["SUISSE", 8.2, 46.8],
  ["ALLEMAGNE", 10.6, 49.8],
  ["BELGIQUE", 4.8, 50.75],
  ["ANGLETERRE", -1.8, 51.25],
  ["La Manche", -2.15, 49.94],
  ["Océan Atlantique", -5.3, 45.4],
  ["Mer Méditerranée", 5.5, 41.45],
  ["Lille", 3.06, 50.63],
  ["Brest", -4.49, 48.39],
  ["Rouen", 1.1, 49.44],
  ["Tours", 0.69, 47.39],
  ["Dijon", 5.04, 47.32],
  ["Limoges", 1.26, 45.83],
  ["Biarritz", -1.55, 43.48],
  ["Bastia", 9.45, 42.7],
  ["Nice", 7.26, 43.71],
  ["Reims", 4.03, 49.26],
  ["Montpellier", 3.88, 43.61],
] as const;

function baseMap() {
  return {
    version: 8,
    sources: {
      geography: {
        type: "geojson",
        data: new URL(geography, location.href).href,
      },
      regions: {
        type: "geojson",
        data: new URL("/regions-2025.geojson", location.href).href,
      },
      captions: {
        type: "geojson",
        data: {
          type: "FeatureCollection",
          features: captions.map(([name, lon, lat], i) => ({
            type: "Feature",
            geometry: { type: "Point", coordinates: [lon, lat] },
            properties: {
              name,
              kind: i < 6 ? "country" : i < 9 ? "sea" : "city",
            },
          })),
        },
      },
    },
    layers: [
      {
        id: "water",
        type: "background",
        paint: {
          "background-color": "#cee3f2",
        },
      },
      {
        id: "countries",
        type: "fill",
        source: "geography",
        filter: ["==", "kind", "land"],
        paint: {
          "fill-color": "#edeee9",
          "fill-outline-color": "#d4d7d2",
        },
      },
      {
        id: "france",
        type: "fill",
        source: "regions",
        paint: {
          "fill-color": "#fbfaf6",
        },
      },
      {
        id: "district",
        type: "line",
        source: "geography",
        filter: ["==", "kind", "district"],
        paint: {
          "line-color": "#deded7",
          "line-width": 0.8,
          "line-opacity": 0.35,
        },
      },
      {
        id: "rivers",
        type: "line",
        source: "geography",
        filter: ["==", "kind", "river"],
        paint: {
          "line-color": "#b3d5eb",
          "line-width": 1,
          "line-opacity": 0.5,
        },
      },
      {
        id: "boundaries",
        type: "line",
        source: "regions",
        paint: {
          "line-color": "#bdc9c3",
          "line-width": 1.1,
          "line-opacity": 0.5,
        },
      },
      {
        id: "captions",
        type: "symbol",
        source: "captions",
        layout: {
          "text-field": ["get", "name"],
          "text-font": ["Arial"],
          "text-size": [
            "step",
            ["zoom"],
            0,
            4.7,
            ["match", ["get", "kind"], "country", 12, "sea", 13, 11],
          ],
          "text-letter-spacing": [
            "match",
            ["get", "kind"],
            "country",
            0.16,
            "sea",
            0.08,
            0.01,
          ],
          "text-padding": 6,
        },
        paint: {
          "text-opacity": [
            "step",
            ["zoom"],
            0,
            4.7,
            ["match", ["get", "kind"], "city", 0, 0.55],
          ],
          "text-color": ["match", ["get", "kind"], "sea", "#6a96af", "#919993"],
        },
      },
    ],
    transition: { duration: 0, delay: 0 },
  } satisfies StyleSpecification;
}

export default function TerritoryMap({
  observations,
  territories,
  theme,
  selected,
  onSelect,
  floating,
  hovered,
  onHover,
}: MapProps) {
  const ref = useRef<MapRef>(null);
  const [compact, setCompact] = useState(false);
  const [ready, setReady] = useState(false);
  const [failed, setFailed] = useState(false);
  const { hover, pointed, point } = useMapHover({ hovered, onHover });
  const mapStyle = useMemo(() => baseMap(), []);

  const reset = useCallback(() => {
    const map = ref.current;

    if (!map) return;
    const { clientWidth: w, clientHeight: h } = map.getContainer();
    setCompact(w < 650 || h < 450);

    const inset = panelInset(floating, w);

    if (map.getPadding().left !== inset)
      map.setPadding({ top: 0, right: 0, bottom: 0, left: inset });

    const margin = w < 600 ? 18 : 42;
    map.fitBounds(
      [
        [-5.15, 41.24],
        [9.67, 51.15],
      ],
      {
        padding: {
          left: margin,
          right: margin,
          top: Math.min(50, h / 10),
          bottom: Math.min(50, h / 10),
        },
        duration: 0,
      },
    );
  }, [floating]);

  useEffect(() => {
    if (!ready) return;
    reset();
  }, [ready, reset]);

  useEffect(() => {
    const map = ref.current;

    if (!ready || !map || !selected) return;
    const { x, y } = map.project([selected.longitude, selected.latitude]);
    const { clientWidth: w, clientHeight: h } = map.getContainer();

    const left = panelInset(floating, w) + 35;

    if (x < left || x > w - 35 || y < 35 || y > h - 35)
      map.jumpTo({ center: [selected.longitude, selected.latitude] });
  }, [ready, selected, floating]);

  if (failed)
    return (
      <p role="status" className="p-6">
        Carte indisponible sur cet appareil. Utilisez la liste des territoires.
      </p>
    );

  return (
    <section
      aria-label="Carte des territoires"
      className="relative size-full overflow-hidden bg-paper"
    >
      <MapLibre
        ref={ref}
        mapStyle={mapStyle}
        initialViewState={{ longitude: 2.25, latitude: 46.5, zoom: 5 }}
        fadeDuration={0}
        renderWorldCopies={false}
        minZoom={3}
        maxZoom={13}
        attributionControl={false}
        dragRotate={false}
        touchPitch={false}
        pitchWithRotate={false}
        keyboard={false}
        locale={{ "Map.Title": "Carte" }}
        cursor={pointed ? "pointer" : "grab"}
        onLoad={() => {
          if (ref.current) addBadges(ref.current);
          setReady(true);
        }}
        onResize={reset}
        onError={(e) => {
          if (e.error.message.includes("WebGL")) setFailed(true);
        }}
        onClick={(e) => {
          const code = featureCode(e);

          if (code) onSelect(code);
        }}
        onMouseMove={(e) => {
          point(featureCode(e) ?? undefined);
        }}
        onMouseLeave={() => point(undefined)}
        onMouseOut={() => point(undefined)}
        interactiveLayerIds={ready ? territoryLayerIds : []}
      >
        {ready && (
          <TerritoryLayers
            Layer={Layer}
            Source={Source}
            selected={selected}
            hovered={hover}
            compact={compact}
            territories={territories}
            observations={observations}
            theme={theme}
            font="Arial Bold"
          />
        )}
      </MapLibre>
      <ButtonGroup
        className="absolute right-4 top-4"
        orientation="vertical"
        aria-label="Contrôles de la carte"
      >
        {[
          { label: "Zoom avant", icon: PlusIcon, step: 1 },
          { label: "Zoom arrière", icon: MinusIcon, step: -1 },
          { label: "Recentrer sur la France", icon: CrosshairIcon, step: 0 },
        ].map(({ label, icon: Icon, step }) => (
          <Tooltip key={label}>
            <TooltipTrigger asChild>
              <Button
                size="control"
                variant="outline"
                aria-label={label}
                onClick={(event) => {
                  const map = ref.current;

                  if (!step) reset();
                  else if (map)
                    map.zoomTo(map.getZoom() + step, {
                      duration:
                        event.detail === 0 ||
                        window.matchMedia("(prefers-reduced-motion: reduce)")
                          .matches
                          ? 0
                          : 180,
                    });
                }}
              >
                <Icon weight={step ? "bold" : "duotone"} className="size-4.5" />
              </Button>
            </TooltipTrigger>
            <TooltipContent side="left">{label}</TooltipContent>
          </Tooltip>
        ))}
      </ButtonGroup>
      <div className="absolute bottom-1 right-2 text-xs text-body">
        <a href="https://etalab-datasets.geo.data.gouv.fr/contours-administratifs/2025/geojson/">
          Etalab 2025
        </a>{" "}
        · Natural Earth · MapLibre
      </div>
    </section>
  );
}
