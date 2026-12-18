-- Clay shrink-swell exposure (RGA 2026) and Géorisques seismic zoning + flood TRI, LEM-21.

insert into public.sources (code, name, publisher, license, homepage_url)
values
  ('rga', 'Bâtiments exposés au retrait-gonflement des argiles par commune (carte 2026)',
   'ClimaScore (d''après BRGM et BD TOPO)', 'Licence Ouverte 2.0',
   'https://www.data.gouv.fr/datasets/batiments-exposes-au-retrait-gonflement-des-argiles-par-commune-carte-2026/'),
  ('georisques', 'Géorisques : zonage sismique et territoires à risque important d''inondation (TRI)',
   'Géorisques (ministère chargé de l''environnement)', 'Licence Ouverte 2.0',
   'https://www.georisques.gouv.fr/doc-api');

insert into public.indicators (theme, code, label, unit, definition, source_code)
values
  ('clay_risk', 'buildings', 'Bâtiments recensés (RGA)', 'bâtiments',
   'Nombre de bâtiments pris en compte dans le calcul communal d''exposition au retrait-gonflement des argiles.',
   'rga'),
  ('clay_risk', 'high_exposure_pct', 'Bâtiments en exposition forte aux argiles', '%',
   'Part des bâtiments de la commune situés en zone d''aléa fort de retrait-gonflement des argiles.',
   'rga'),
  ('clay_risk', 'medium_exposure_pct', 'Bâtiments en exposition moyenne aux argiles', '%',
   'Part des bâtiments de la commune situés en zone d''aléa moyen de retrait-gonflement des argiles.',
   'rga'),
  ('clay_risk', 'low_exposure_pct', 'Bâtiments en exposition faible aux argiles', '%',
   'Part des bâtiments de la commune situés en zone d''aléa faible de retrait-gonflement des argiles.',
   'rga'),
  ('clay_risk', 'no_exposure_pct', 'Bâtiments hors aléa argiles', '%',
   'Part des bâtiments de la commune situés hors zone d''aléa de retrait-gonflement des argiles.',
   'rga'),
  ('clay_risk', 'exposure_class', 'Classe communale d''exposition aux argiles', 'fort, moyen, faible ou nulle',
   'Niveau dominant d''exposition au retrait-gonflement des argiles retenu pour la commune.',
   'rga'),
  ('seismic_tri', 'seismic_zone', 'Zone de sismicité réglementaire', '1 à 5',
   'Classe de sismicité réglementaire de la commune (1 : très faible, 2 : faible, 3 : modérée, 4 : moyenne, 5 : forte).',
   'georisques'),
  ('seismic_tri', 'seismic_label', 'Libellé de la zone de sismicité', 'libellé',
   'Libellé officiel de la zone de sismicité publié par Géorisques.',
   'georisques'),
  ('seismic_tri', 'in_flood_tri', 'Dans un territoire à risque important d''inondation (TRI)', 'oui ou non',
   'La commune appartient à au moins un territoire à risque important d''inondation.',
   'georisques'),
  ('seismic_tri', 'tri_count', 'Nombre de TRI couvrant la commune', 'territoires',
   'Nombre de territoires à risque important d''inondation distincts qui incluent la commune.',
   'georisques');

-- One row per covered metropolitan commune (34 384 communes). Absence means not covered by the map.
create table public.clay_risk_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null check (level = 'commune'),
  code text not null,
  year integer not null,
  buildings integer not null check (buildings >= 0),
  high_exposure_pct numeric(5, 2) not null check (high_exposure_pct between 0 and 100),
  medium_exposure_pct numeric(5, 2) not null check (medium_exposure_pct between 0 and 100),
  low_exposure_pct numeric(5, 2) not null check (low_exposure_pct between 0 and 100),
  no_exposure_pct numeric(5, 2) not null check (no_exposure_pct between 0 and 100),
  exposure_class text not null check (exposure_class in ('fort', 'moyen', 'faible', 'nulle')),
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);

-- One row per commune of the COG (34 875 communes). `seismic_zone` is NULL when not mapped.
create table public.seismic_tri_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null check (level = 'commune'),
  code text not null,
  year integer not null,
  seismic_zone integer check (seismic_zone between 1 and 5),
  seismic_label text,
  in_flood_tri boolean not null,
  tri_count integer not null check (tri_count >= 0),
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code),
  check ((seismic_zone is null) = (seismic_label is null)),
  check (in_flood_tri = (tri_count > 0))
);
