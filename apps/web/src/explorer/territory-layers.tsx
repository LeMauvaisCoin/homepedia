import { useMemo } from "react";
import type * as Local from "react-map-gl/maplibre";
import type * as Hosted from "react-map-gl/mapbox";
import { formatMetric, isLowCount, primaryIndicator } from "./metrics";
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
  active: string;
  compact: boolean;
  Layer: typeof Local.Layer | typeof Hosted.Layer;
  Source: typeof Local.Source | typeof Hosted.Source;
  font: string;
};

export function TerritoryLayers({
  active,
  compact,
  observations,
  territories,
  theme,
  Layer,
  Source,
  font,
}: LayersProps) {
  const points = useMemo(() => {
    return {
      type: "FeatureCollection" as const,
      features: territories.map((t) => {
        const observation = observations.get(t.code);
        const missing = observation?.values[primaryIndicator(theme)] == null;
        const low = isLowCount(theme, observation);

        return {
          type: "Feature" as const,
          geometry: {
            type: "Point" as const,
            coordinates: [t.longitude, t.latitude],
          },
          properties: {
            name: t.name,
            code: t.code,
            metric: missing ? "N.D." : formatMetric(theme, observation),
            color: low ? "#ad7300" : missing ? "#919ca7" : accent,
            priority: t.code === active ? 0 : low ? 3 : missing ? 2 : 1,
          },
        };
      }),
    };
  }, [territories, observations, theme, active]);

  return (
    <Source id="places-data" type="geojson" data={points}>
      <Layer
        id="places"
        source="places-data"
        type="circle"
        paint={{
          "circle-radius": ["case", ["==", ["get", "code"], active], 9, 5],
          "circle-color": ["get", "color"],
          "circle-stroke-width": 2,
          "circle-stroke-color": "#fff",
        }}
      />
      <Layer
        id="labels"
        source="places-data"
        type="symbol"
        filter={compact ? ["==", "code", active] : ["has", "code"]}
        layout={{
          "symbol-sort-key": ["get", "priority"],
          "icon-image": [
            "case",
            ["==", ["get", "code"], active],
            "active",
            ["==", ["get", "priority"], 3],
            "small",
            "normal",
          ],
          "icon-text-fit": "both",
          "icon-text-fit-padding": [4, 3, 4, 3],
          "text-field": ["get", "metric"],
          "text-offset": [0, -2],
          "text-size": 13,
          "text-font": [font],
          "text-padding": 1,
          "icon-padding": 0,
          "text-max-width": 20,
        }}
        paint={{
          "text-color": [
            "case",
            ["==", ["get", "code"], active],
            "#fff",
            "#152233",
          ],
        }}
      />
      {["names", "active-name"].map((id) => {
        const focused = id === "active-name";

        return (
          <Layer
            key={id}
            id={id}
            beforeId={focused ? undefined : "labels"}
            filter={focused ? ["==", "code", active] : ["!=", "code", active]}
            type="symbol"
            source="places-data"
            layout={{
              "symbol-sort-key": ["get", "priority"],
              "text-field": ["get", "name"],
              "text-font": [font],
              "text-size": compact ? 11 : 12,
              "text-anchor": "top",
              "text-offset": [0, focused ? 1.1 : 0.9],
              "text-padding": 2,
            }}
            paint={{
              "text-color": focused ? "#152233" : "#263640",
              "text-halo-color": "#fff",
              "text-halo-width": 1.5,
            }}
          />
        );
      })}
    </Source>
  );
}
