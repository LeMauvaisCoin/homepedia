import Mapbox, {
  Layer,
  Source,
  NavigationControl,
  type MapRef,
} from "react-map-gl/mapbox";
import "mapbox-gl/dist/mapbox-gl.css";
import { lazy, useCallback, useEffect, useRef, useState } from "react";

import { env } from "@/env";
import type { MapProps } from "./territory-map";
import {
  TerritoryLayers,
  featureCode,
  addBadges,
  useMapHover,
  panelInset,
  territoryLayerIds,
} from "./territory-layers";

const LocalMap = lazy(() => import("./territory-map"));

function softPaint(id: string) {
  if (id.startsWith("admin-"))
    return { id, name: "line-opacity", value: 0.4 } as const;

  if (id.startsWith("settlement-"))
    return { id, name: "text-opacity", value: 0.35 } as const;

  return id.endsWith("-label")
    ? ({ id, name: "text-opacity", value: 0.55 } as const)
    : undefined;
}

export default function HostedMap(props: MapProps) {
  const [failed, setFailed] = useState(false);
  const [ready, setReady] = useState(false);
  const [compact, setCompact] = useState(false);
  const map = useRef<MapRef>(null);

  const { selected, territories, observations, theme, onSelect, floating } =
    props;

  const { hover, pointed, point } = useMapHover(props);

  const frame = useCallback(() => {
    const current = map.current;

    if (!current) return;
    const { clientWidth: w, clientHeight: h } = current.getContainer();
    const inset = panelInset(floating, w);

    if (current.getPadding().left !== inset)
      current.setPadding({ top: 0, right: 0, bottom: 0, left: inset });
    const margin = w < 600 ? 18 : 42;

    current.fitBounds(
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
    if (ready) frame();
  }, [ready, frame]);

  useEffect(() => {
    const current = map.current?.getMap();

    if (!ready || !current) return undefined;

    const previous = current.getStyle().layers.flatMap(({ id }) => {
      const paint = softPaint(id);

      if (!paint) return [];
      const value = current.getPaintProperty(id, paint.name);
      current.setPaintProperty(id, paint.name, paint.value);

      return [{ ...paint, value }];
    });

    return () => {
      if (!current.getStyle()) return;

      for (const { id, name, value } of previous)
        current.setPaintProperty(id, name, value);
      current.setPadding({ top: 0, right: 0, bottom: 0, left: 0 });
    };
  }, [ready]);

  useEffect(() => {
    const current = map.current;

    if (!ready || !selected || !current) return;
    const { longitude, latitude } = selected;
    const inset = panelInset(floating, current.getContainer().clientWidth);

    if (
      !current.getBounds()?.contains([longitude, latitude]) ||
      (inset > 0 && current.project([longitude, latitude]).x < inset)
    )
      current.jumpTo({ center: [longitude, latitude] });
  }, [selected, ready, floating]);

  if (failed) return <LocalMap {...props} />;

  return (
    <section
      aria-label="Carte des territoires"
      className="relative size-full overflow-hidden bg-paper"
    >
      <Mapbox
        dragRotate={false}
        touchPitch={false}
        pitchWithRotate={false}
        keyboard={false}
        ref={map}
        mapboxAccessToken={env.VITE_MAPBOX_TOKEN}
        mapStyle="mapbox://styles/mapbox/light-v11"
        initialViewState={{ longitude: 2.25, latitude: 46.5, zoom: 4.7 }}
        renderWorldCopies={false}
        fadeDuration={0}
        cursor={pointed ? "pointer" : "grab"}
        onLoad={() => {
          if (!map.current) return;
          setCompact(map.current.getContainer().clientWidth < 650);
          addBadges(map.current);
          setReady(true);
        }}
        onResize={(event) => {
          setCompact(event.target.getContainer().clientWidth < 650);
          frame();
        }}
        interactiveLayerIds={ready ? territoryLayerIds : []}
        onMouseMove={(event) => {
          point(featureCode(event) ?? undefined);
        }}
        onMouseLeave={() => point(undefined)}
        onMouseOut={() => point(undefined)}
        onClick={(event) => {
          const code = featureCode(event);

          if (code) onSelect(code);
        }}
        onError={() => setFailed(true)}
        locale={{
          "NavigationControl.ZoomIn": "Zoom avant",
          "NavigationControl.ZoomOut": "Zoom arrière",
          "Map.Title": "Carte",
        }}
      >
        <NavigationControl showCompass={false} />
        {ready && (
          <TerritoryLayers
            Layer={Layer}
            Source={Source}
            selected={selected}
            hovered={hover}
            territories={territories}
            theme={theme}
            observations={observations}
            compact={compact}
            font="Open Sans Bold"
          />
        )}
      </Mapbox>
    </section>
  );
}
