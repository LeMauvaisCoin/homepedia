-- Zoning of the local urban plans (Géoportail de l'urbanisme), LEM-18.

insert into public.sources (code, name, publisher, license, homepage_url)
values
  ('gpu-zonage', 'Zonage des documents d''urbanisme', 'Géoportail de l''urbanisme (IGN, DGALN)',
   'Licence Ouverte 2.0', 'https://www.geoportail-urbanisme.gouv.fr/');

-- One row per zone of a PLU or PLUi, as its authority published it. Not an
-- indicator: the polygons are drawn on the map and name the rules of a place.
-- `commune_code` is the commune that holds a point of the zone; null when the
-- point falls in no contour (sea, or a commune without one).
create table public.urban_zones (
  publication_id bigint not null references public.publications (id) on delete cascade,
  gid bigint not null,
  plan text not null,
  geography_version text,
  level text check (level = 'commune'),
  commune_code text,
  label text not null,
  description text,
  zone_type text not null check (zone_type in ('U', 'AUc', 'AUs', 'A', 'Ah', 'N', 'Nh')),
  validated_on date,
  geometry extensions.geometry(MultiPolygon, 4326) not null,
  primary key (publication_id, gid),
  foreign key (geography_version, level, commune_code)
    references public.territories (geography_version, level, code)
);

create index urban_zones_geometry_idx on public.urban_zones using gist (geometry);
create index urban_zones_commune_idx on public.urban_zones (publication_id, commune_code);
