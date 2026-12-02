import type { SalesObservation, Territory } from "@homepedia/api-client";
import type { StyleSpecification } from "mapbox-gl";
import { useCallback, useEffect, useRef, useState } from "react";
import Mapbox, {
  Marker as MapboxMarker,
  NavigationControl as MapboxNavigation,
  type MapRef as MapboxRef,
} from "react-map-gl/mapbox";
import MapLibre, {
  Marker as LibreMarker,
  NavigationControl as LibreNavigation,
  type MapRef as LibreRef,
} from "react-map-gl/maplibre";
import "mapbox-gl/dist/mapbox-gl.css";
import "maplibre-gl/dist/maplibre-gl.css";
import { Button } from "@/components/ui/button";
import { env } from "@/env";
import { salesStatus, salesStatusLabel } from "./observations";

const regionalMap = {
  version: 8,
  sources: {
    regions: {
      type: "geojson",
      data: new URL(
        `${import.meta.env.BASE_URL}regions-2025.geojson`,
        window.location.origin,
      ).href,
    },
  },
  layers: [
    {
      id: "water",
      type: "background",
      paint: { "background-color": "#e6eef1" },
    },
    {
      id: "land",
      type: "fill",
      source: "regions",
      paint: { "fill-color": "#f8f6ea" },
    },
    {
      id: "regions",
      type: "line",
      source: "regions",
      paint: { "line-color": "#a8bab1" },
    },
  ],
} satisfies StyleSpecification;

interface TerritoryMapProps {
  territories: Territory[];
  observations: ReadonlyMap<string, SalesObservation>;
  selected: string | undefined;
  onSelect: (code: string) => void;
  busy: boolean;
  missingIndicators: boolean;
  territoriesFailed: boolean;
}

export default function TerritoryMap({
  territories,
  observations,
  selected,
  onSelect,
  busy,
  missingIndicators,
  territoriesFailed,
}: TerritoryMapProps) {
  const mapRef = useRef<MapboxRef | LibreRef>(null);
  const [unavailable, setUnavailable] = useState(false);
  const [localStyle, setLocalStyle] = useState(!env.VITE_MAPBOX_TOKEN);
  const [ready, setReady] = useState(false);
  const Map = localStyle ? MapLibre : Mapbox;
  const Marker = localStyle ? LibreMarker : MapboxMarker;
  const NavigationControl = localStyle ? LibreNavigation : MapboxNavigation;

  const fitPage = useCallback(() => {
    const map = mapRef.current;
    const first = territories[0];

    if (!map || !first) return;

    let west = first.longitude;
    let east = first.longitude;
    let south = first.latitude;
    let north = first.latitude;

    for (const { longitude, latitude } of territories) {
      west = Math.min(west, longitude);
      east = Math.max(east, longitude);
      south = Math.min(south, latitude);
      north = Math.max(north, latitude);
    }

    map.fitBounds(
      [
        [west, south],
        [east, north],
      ],
      {
        duration: 0,
        maxZoom: 9,
        padding: { left: 36, right: 112, top: 44, bottom: 56 },
      },
    );
  }, [territories]);

  useEffect(() => {
    if (ready) fitPage();
  }, [fitPage, ready]);

  useEffect(() => {
    if (!ready) return;
    const territory = territories.find(({ code }) => code === selected);
    const map = mapRef.current;

    if (
      territory &&
      map &&
      !map.getBounds()?.contains([territory.longitude, territory.latitude])
    ) {
      map.jumpTo({ center: [territory.longitude, territory.latitude] });
    }
  }, [ready, selected, territories]);

  return (
    <figure
      className="explorer-map"
      aria-busy={busy}
      aria-label="Carte des communes"
    >
      <div className="explorer-map-stage">
        {unavailable ? (
          <p className="explorer-map-message" role="status">
            La carte est indisponible sur cet appareil. Utilisez la liste des
            communes.
          </p>
        ) : (
          <Map
            ref={(map: MapboxRef | LibreRef | null) => {
              mapRef.current = map;
            }}
            initialViewState={{ longitude: 4.3, latitude: 45.6, zoom: 5.2 }}
            {...(!localStyle
              ? { mapboxAccessToken: env.VITE_MAPBOX_TOKEN }
              : {})}
            mapStyle={
              localStyle ? regionalMap : "mapbox://styles/mapbox/light-v11"
            }
            renderWorldCopies={false}
            dragRotate={false}
            pitchWithRotate={false}
            scrollZoom={false}
            cooperativeGestures
            locale={{
              "Map.Title": "Carte",
              "NavigationControl.ZoomIn": "Zoom avant",
              "NavigationControl.ZoomOut": "Zoom arrière",
              "AttributionControl.ToggleAttribution": "Afficher les crédits",
              "FullscreenControl.Enter": "Plein écran",
              "FullscreenControl.Exit": "Quitter le plein écran",
              "ScrollZoomBlocker.CtrlMessage":
                "Utilisez Ctrl + défilement pour zoomer sur la carte",
              "ScrollZoomBlocker.CmdMessage":
                "Utilisez ⌘ + défilement pour zoomer sur la carte",
              "TouchPanBlocker.Message":
                "Utilisez deux doigts pour déplacer la carte",
            }}
            onLoad={() => setReady(true)}
            onError={() => {
              if (!localStyle) {
                setReady(false);
                setLocalStyle(true);
              } else if (!mapRef.current) {
                setUnavailable(true);
              }
            }}
          >
            <NavigationControl showCompass={false} position="top-right" />
            {territories.map((territory) => {
              const active = territory.code === selected;
              const status = salesStatus(observations.get(territory.code));

              return (
                <Marker
                  key={territory.code}
                  longitude={territory.longitude}
                  latitude={territory.latitude}
                >
                  <button
                    className="explorer-pin"
                    type="button"
                    data-status={busy || missingIndicators ? "pending" : status}
                    aria-pressed={active}
                    aria-description={
                      busy || missingIndicators
                        ? undefined
                        : salesStatusLabel[status]
                    }
                    aria-label={`Sélectionner ${territory.name} sur la carte`}
                    onClick={() => onSelect(territory.code)}
                  >
                    <span className="explorer-dot" />
                    <span className="explorer-pin-label">{territory.name}</span>
                  </button>
                </Marker>
              );
            })}
          </Map>
        )}
        {ready && !unavailable && territories.length > 0 && (
          <div className="explorer-map-reset">
            <Button type="button" size="sm" variant="outline" onClick={fitPage}>
              Recentrer
            </Button>
          </div>
        )}
        {!unavailable && territories.length === 0 && (
          <p className="explorer-map-message" role="status">
            {territoriesFailed
              ? "Les communes de la carte sont indisponibles."
              : busy
                ? "Chargement de la carte…"
                : "Aucune commune à placer sur la carte."}
          </p>
        )}
      </div>
      <figcaption className="explorer-map-caption">
        {missingIndicators ? (
          <p>Les indicateurs sont indisponibles pour le moment.</p>
        ) : (
          <ul className="explorer-legend" aria-label="Légende des prix au m²">
            {Object.entries(salesStatusLabel).map(([status, label]) => (
              <li key={status} data-status={status}>
                <span className="explorer-dot" />
                {label}
              </li>
            ))}
          </ul>
        )}
        <p>
          Centres des communes de cette page.{" "}
          {localStyle && (
            <a href="https://etalab-datasets.geo.data.gouv.fr/contours-administratifs/2025/geojson/">
              Contours Etalab 2025
            </a>
          )}
        </p>
      </figcaption>
    </figure>
  );
}
