-- Rents (rent map 2025) and risks (GASPAR extract), LEM-18.

insert into public.sources (code, name, publisher, license, homepage_url)
values
  ('loyers', 'Carte des loyers 2025', 'Ministère chargé du logement, d''après l''ANIL',
   'Licence Ouverte 2.0', 'https://www.data.gouv.fr/datasets/carte-des-loyers-indicateurs-de-loyers-dannonce-par-commune-en-2025'),
  ('gaspar', 'GASPAR : procédures administratives relatives aux risques', 'Géorisques (ministère chargé de l''environnement)',
   'Licence Ouverte 2.0', 'https://www.georisques.gouv.fr/donnees/bases-de-donnees/base-gaspar');

insert into public.indicators (theme, code, label, unit, definition, source_code)
values
  ('rents', 'rent_m2', 'Loyer d''annonce au m²', '€/m² charges comprises',
   'Loyer mensuel charges comprises par m², prédit à partir des annonces. Un loyer d''annonce, pas un loyer signé.',
   'loyers'),
  ('rents', 'rent_m2_low', 'Borne basse du loyer au m²', '€/m² charges comprises',
   'Borne basse de l''intervalle de prédiction du loyer.', 'loyers'),
  ('rents', 'rent_m2_high', 'Borne haute du loyer au m²', '€/m² charges comprises',
   'Borne haute de l''intervalle de prédiction du loyer.', 'loyers'),
  ('rents', 'estimated_on', 'Maille de l''estimation', 'commune, EPCI ou maille',
   'Zone dont les annonces fondent l''estimation : la commune, son EPCI, ou une maille de communes voisines quand la commune a trop peu d''annonces.',
   'loyers'),
  ('rents', 'observations', 'Annonces dans la commune', 'annonces',
   'Nombre d''annonces observées dans la commune pour ce segment.', 'loyers'),
  ('risks', 'disaster_orders', 'Reconnaissances de catastrophe naturelle', 'reconnaissances',
   'Nombre de reconnaissances de l''état de catastrophe naturelle depuis 1982 : une par arrêté et par péril.',
   'gaspar'),
  ('risks', 'flood_orders', 'Reconnaissances pour inondation', 'reconnaissances',
   'Reconnaissances pour inondation, coulée de boue, remontée de nappe ou lave torrentielle.',
   'gaspar'),
  ('risks', 'drought_orders', 'Reconnaissances pour sécheresse', 'reconnaissances',
   'Reconnaissances pour sécheresse, à l''origine du retrait-gonflement des argiles.',
   'gaspar'),
  ('risks', 'ground_movement_orders', 'Reconnaissances pour mouvement de terrain', 'reconnaissances',
   'Reconnaissances pour mouvement, glissement, effondrement de terrain ou éboulement.',
   'gaspar'),
  ('risks', 'last_disaster_year', 'Dernière catastrophe naturelle reconnue', 'année',
   'Année de début du dernier événement reconnu. Vide si la commune n''a aucune reconnaissance.',
   'gaspar'),
  ('risks', 'prevention_plans', 'Plans de prévention des risques naturels opposables', 'plans',
   'Nombre de PPRN approuvés ou appliqués par anticipation qui couvrent la commune.',
   'gaspar'),
  ('risks', 'flood_prevention_plans', 'Plans de prévention du risque inondation opposables', 'plans',
   'Nombre de PPRN opposables dont le risque est l''inondation.', 'gaspar'),
  ('risks', 'in_flood_atlas', 'Dans un atlas des zones inondables', 'oui ou non',
   'La commune figure dans au moins un atlas des zones inondables.', 'gaspar'),
  ('risks', 'flood_risk', 'Risque majeur : inondation', 'oui ou non',
   'La préfecture classe la commune à risque d''inondation dans son dossier départemental des risques majeurs.',
   'gaspar'),
  ('risks', 'ground_movement_risk', 'Risque majeur : mouvement de terrain', 'oui ou non',
   'Commune classée à risque de mouvement de terrain dans le dossier départemental des risques majeurs.',
   'gaspar'),
  ('risks', 'earthquake_risk', 'Risque majeur : séisme', 'oui ou non',
   'Commune classée à risque sismique dans le dossier départemental des risques majeurs.',
   'gaspar'),
  ('risks', 'wildfire_risk', 'Risque majeur : feu de forêt', 'oui ou non',
   'Commune classée à risque de feu de forêt dans le dossier départemental des risques majeurs.',
   'gaspar'),
  ('risks', 'industrial_risk', 'Risque majeur : industriel', 'oui ou non',
   'Commune classée à risque industriel dans le dossier départemental des risques majeurs.',
   'gaspar'),
  ('risks', 'nuclear_risk', 'Risque majeur : nucléaire', 'oui ou non',
   'Commune classée à risque nucléaire dans le dossier départemental des risques majeurs.',
   'gaspar'),
  ('risks', 'dam_failure_risk', 'Risque majeur : rupture de barrage', 'oui ou non',
   'Commune classée à risque de rupture de barrage dans le dossier départemental des risques majeurs.',
   'gaspar');

-- One row per commune or arrondissement and segment. A territory without a
-- row is not in the rent map. No other level: a rent is not averaged.
create table public.rents_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null check (level in ('commune', 'arrondissement')),
  code text not null,
  year integer not null,
  segment text not null
    check (segment in ('flat', 'flat_1_2_rooms', 'flat_3_rooms_plus', 'house')),
  rent_m2 numeric(5, 2) not null check (rent_m2 > 0),
  rent_m2_low numeric(5, 2) not null,
  rent_m2_high numeric(5, 2) not null,
  estimated_on text not null check (estimated_on in ('commune', 'EPCI', 'maille')),
  observations integer not null check (observations >= 0),
  primary key (publication_id, level, code, year, segment),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);

-- One row per commune of the COG: a commune absent from a register has no
-- record in it, hence true zeros. `year` is the year of the extract.
create table public.risks_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null check (level = 'commune'),
  code text not null,
  year integer not null,
  disaster_orders integer not null check (disaster_orders >= 0),
  flood_orders integer not null,
  drought_orders integer not null,
  ground_movement_orders integer not null,
  last_disaster_year integer,
  prevention_plans integer not null,
  flood_prevention_plans integer not null,
  in_flood_atlas boolean not null,
  flood_risk boolean not null,
  ground_movement_risk boolean not null,
  earthquake_risk boolean not null,
  wildfire_risk boolean not null,
  industrial_risk boolean not null,
  nuclear_risk boolean not null,
  dam_failure_risk boolean not null,
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code),
  check ((last_disaster_year is null) = (disaster_orders = 0))
);

alter table public.rents_indicators enable row level security;
alter table public.risks_indicators enable row level security;
