import type { Territory, ThemeObservation } from "@homepedia/api-client";
import { markerText } from "./territory-format";
import { memo, useMemo, useRef, useState } from "react";
import type * as Local from "react-map-gl/maplibre";
import type * as Hosted from "react-map-gl/mapbox";
import { isLowCount, primaryIndicator } from "./metrics";
import type { MapProps } from "./territory-map";

const accent = "#f5660a";

function badge(fill: string) {
  const canvas = document.createElement("canvas");
  canvas.width = 128;
  canvas.height = 80;
  const context = canvas.getContext("2d");

  if (!context) throw new Error("Missing canvas context");
  context.fillStyle = fill;
  context.shadowColor = "rgba(15,35,45,.24)";
  context.shadowBlur = 7;
  context.shadowOffsetY = 3;
  context.beginPath();
  context.roundRect(6, 8, 116, 60, 30);
  context.fill();

  return context.getImageData(0, 0, 128, 80);
}

export function featureCode(
  event: Local.MapLayerMouseEvent | Hosted.MapMouseEvent,
) {
  const feature = event.features?.[0];

  if (!feature || !("properties" in feature)) return null;

  const code: unknown = feature.properties?.code;

  return typeof code === "string" ? code : null;
}

/** Merges the pointer on the map with the territory hovered in the list. */
export function useMapHover({
  hovered,
  onHover,
}: Pick<MapProps, "hovered" | "onHover">) {
  const [pointed, setPointed] = useState<string>();
  const last = useRef<string>(undefined);

  function point(code: string | undefined) {
    if (code === last.current) return;
    last.current = code;
    setPointed(code);
    onHover?.(code);
  }

  return { hover: hovered ?? pointed, pointed, point };
}

export function addBadges(map: Local.MapRef | Hosted.MapRef) {
  for (const [name, fill] of [
    ["normal", "#ffffff"],
    ["active", "#152233"],
    ["small", "#fff0d6"],
  ] as const) {
    map.addImage(name, badge(fill), {
      pixelRatio: 2,
      stretchX: [[60, 68]],
      content: [22, 16, 106, 64],
    });
  }
}

type LayersProps = Pick<MapProps, "theme" | "territories" | "observations"> & {
  compact: boolean;
  Layer: typeof Local.Layer | typeof Hosted.Layer;
  Source: typeof Local.Source | typeof Hosted.Source;
  font: string;
};

type Theme = MapProps["theme"];

export const territoryLayerIds = [
  "territory-active-labels",
  "territory-active-names",
  "territory-active-places",
  "territory-labels",
  "territory-names",
  "territory-places",
];

const panelWidth = 400;

/** Width covered on desktop by the floating panel (`left-4` and `w-96`). */
export function panelInset(floating: boolean, mapWidth: number) {
  return floating && mapWidth >= 768 ? panelWidth : 0;
}

function marker(
  { code, name, longitude, latitude }: Territory,
  theme: Theme,
  observation: ThemeObservation | undefined,
  rank: number,
) {
  const low = isLowCount(theme, observation);

  return {
    type: "Feature" as const,
    geometry: {
      type: "Point" as const,
      coordinates: [longitude, latitude],
    },
    properties: {
      name,
      code,
      rank,
      low,
      metric: markerText(theme, observation),
      color: low
        ? "#ad7300"
        : observation?.values[primaryIndicator(theme)] == null
          ? "#919ca7"
          : accent,
    },
  };
}

const BaseLayers = /* @__PURE__ */ memo(function BaseLayers({
  territories,
  observations,
  theme,
  compact,
  Layer,
  Source,
  font,
}: LayersProps) {
  const points = useMemo(() => {
    const known: Territory[] = [];
    const low: Territory[] = [];
    const missing: Territory[] = [];
    const indicator = primaryIndicator(theme);

    for (const territory of territories) {
      const observation = observations.get(territory.code);

      if (isLowCount(theme, observation)) low.push(territory);
      else if (observation?.values[indicator] == null) missing.push(territory);
      else known.push(territory);
    }

    const ordered = [...known, ...low, ...missing];

    return {
      type: "FeatureCollection" as const,
      features: ordered.map((t, rank) =>
        marker(t, theme, observations.get(t.code), rank),
      ),
    };
  }, [territories, observations, theme]);

  return (
    <Source id="territory-data" type="geojson" data={points}>
      <Layer
        id="territory-places"
        source="territory-data"
        type="circle"
        paint={{
          "circle-radius": ["interpolate", ["linear"], ["zoom"], 5, 4, 8, 5.5],
          "circle-color": ["get", "color"],
          "circle-stroke-width": 1.5,
          "circle-stroke-color": "#fff",
        }}
      />
      <Layer
        id="territory-names"
        source="territory-data"
        type="symbol"
        filter={[
          "step",
          ["zoom"],
          ["<", ["get", "rank"], 18],
          6,
          ["<", ["get", "rank"], 40],
          7,
          true,
        ]}
        layout={{
          "symbol-sort-key": ["get", "rank"],
          "text-field": ["get", "name"],
          "text-font": [font],
          "text-size": 11,
          "text-anchor": "top",
          "text-offset": [0, 0.8],
          "text-padding": ["step", ["zoom"], 8, 7, 3],
        }}
        paint={{
          "text-color": "#46545d",
          "text-halo-color": "#fff",
          "text-halo-width": 1.5,
        }}
      />
      <Layer
        id="territory-labels"
        source="territory-data"
        type="symbol"
        filter={[
          "all",
          ["!=", ["get", "metric"], "N.D."],
          [
            "step",
            ["zoom"],
            ["<", ["get", "rank"], 18],
            6,
            ["<", ["get", "rank"], 40],
            7,
            true,
          ],
        ]}
        layout={{
          visibility: compact ? "none" : "visible",
          "symbol-sort-key": ["get", "rank"],
          "icon-image": ["case", ["get", "low"], "small", "normal"],
          "icon-text-fit": "both",
          "icon-text-fit-padding": [3, 3, 3, 3],
          "icon-padding": 4,
          "text-field": ["get", "metric"],
          "text-font": [font],
          "text-size": 12,
          "text-offset": [0, -2],
          "text-padding": ["step", ["zoom"], 10, 7, 2],
          "text-max-width": 20,
        }}
        paint={{ "text-color": "#152233" }}
      />
    </Source>
  );
});

type TerritoryLayersProps = LayersProps &
  Pick<MapProps, "selected" | "hovered">;

/**
 * Highlights live in their own source. A hover then moves one or two points
 * and never rebuilds the full marker set.
 */
export function TerritoryLayers({
  selected,
  hovered,
  ...base
}: TerritoryLayersProps) {
  const { territories, observations, theme, Layer, Source, font } = base;

  const highlighted = useMemo(() => {
    const target =
      hovered && hovered !== selected?.code
        ? territories.find(({ code }) => code === hovered)
        : undefined;

    return {
      type: "FeatureCollection" as const,
      features: [selected, target].flatMap((t, rank) =>
        t ? [marker(t, theme, observations.get(t.code), rank)] : [],
      ),
    };
  }, [selected, hovered, territories, observations, theme]);

  return (
    <>
      <BaseLayers {...base} />
      <Source id="territory-active" type="geojson" data={highlighted}>
        <Layer
          id="territory-active-places"
          source="territory-active"
          type="circle"
          paint={{
            "circle-radius": 8,
            "circle-color": ["get", "color"],
            "circle-stroke-width": 2.5,
            "circle-stroke-color": "#fff",
          }}
        />
        <Layer
          id="territory-active-names"
          source="territory-active"
          type="symbol"
          layout={{
            "symbol-sort-key": ["get", "rank"],
            "text-field": ["get", "name"],
            "text-font": [font],
            "text-size": 12,
            "text-anchor": "top",
            "text-offset": [0, 1],
            "text-allow-overlap": true,
          }}
          paint={{
            "text-color": "#152233",
            "text-halo-color": "#fff",
            "text-halo-width": 2,
          }}
        />
        <Layer
          id="territory-active-labels"
          source="territory-active"
          type="symbol"
          layout={{
            "symbol-sort-key": ["get", "rank"],
            "icon-image": "active",
            "icon-text-fit": "both",
            "icon-text-fit-padding": [4, 3, 4, 3],
            "icon-allow-overlap": true,
            "text-field": ["get", "metric"],
            "text-font": [font],
            "text-size": 13,
            "text-offset": [0, -2],
            "text-max-width": 20,
            "text-allow-overlap": true,
          }}
          paint={{ "text-color": "#fff" }}
        />
      </Source>
    </>
  );
}
