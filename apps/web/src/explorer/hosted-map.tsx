import Mapbox, {
  Layer,
  Source,
  NavigationControl,
  type MapRef,
} from "react-map-gl/mapbox";
import "mapbox-gl/dist/mapbox-gl.css";
import { lazy, useEffect, useRef, useState } from "react";

import { env } from "@/env";
import type { MapProps } from "./territory-map";
import { TerritoryLayers, featureCode, addBadges } from "./territory-layers";

const LocalMap = lazy(() => import("./territory-map"));

export default function HostedMap(props: MapProps) {
  const [failed, setFailed] = useState(false);
  const [ready, setReady] = useState(false);
  const [compact, setCompact] = useState(false);
  const [hover, setHover] = useState<string | null>(null);
  const map = useRef<MapRef>(null);
  const { selected, territories, observations, theme, onSelect } = props;

  useEffect(() => {
    if (
      ready &&
      selected &&
      !map.current
        ?.getBounds()
        ?.contains([selected.longitude, selected.latitude])
    )
      map.current?.jumpTo({ center: [selected.longitude, selected.latitude] });
  }, [selected, ready]);

  if (failed) return <LocalMap {...props} />;

  return (
    <Mapbox
      ref={map}
      mapboxAccessToken={env.VITE_MAPBOX_TOKEN}
      mapStyle="mapbox://styles/mapbox/light-v11"
      initialViewState={{ longitude: 2.25, latitude: 46.5, zoom: 4.7 }}
      renderWorldCopies={false}
      fadeDuration={0}
      cursor={hover ? "pointer" : "grab"}
      onLoad={() => {
        if (!map.current) return;
        setCompact(map.current.getContainer().clientWidth < 650);
        addBadges(map.current);
        setReady(true);
      }}
      onResize={(event) =>
        setCompact(event.target.getContainer().clientWidth < 650)
      }
      interactiveLayerIds={
        ready ? ["active-name", "labels", "names", "places"] : []
      }
      onMouseMove={(event) => {
        if (!compact) setHover(featureCode(event));
      }}
      onMouseLeave={() => setHover(null)}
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
          territories={territories}
          theme={theme}
          observations={observations}
          active={hover ?? selected?.code ?? ""}
          compact={compact}
          font="Open Sans Bold"
        />
      )}
    </Mapbox>
  );
}
