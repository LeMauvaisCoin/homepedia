-- Building permits, social housing, high school results, tap water control,
-- coastal erosion decree and land cover, LEM-18.

insert into public.sources (code, name, publisher, license, homepage_url)
values
  ('sitadel', 'Sitadel : autorisations d''urbanisme créant des logements',
   'Ministère chargé du logement (SDES)', 'Licence Ouverte 2.0',
   'https://www.data.gouv.fr/datasets/liste-des-permis-de-construire-et-autres-autorisations-durbanisme'),
  ('rpls', 'Répertoire des logements locatifs des bailleurs sociaux (RPLS)',
   'Ministère chargé du logement (SDES)', 'Licence Ouverte 2.0',
   'https://data.statistiques.developpement-durable.gouv.fr/'),
  ('lycees-gt-va', 'Indicateurs de résultat des lycées généraux et technologiques',
   'Ministère de l''Éducation nationale', 'Licence Ouverte 2.0',
   'https://data.education.gouv.fr/explore/dataset/fr-en-indicateurs-de-resultat-des-lycees-gt_v2'),
  ('eau-potable', 'Résultats du contrôle sanitaire de l''eau distribuée',
   'Ministère chargé de la santé', 'Licence Ouverte 2.0',
   'https://www.data.gouv.fr/datasets/resultats-du-controle-sanitaire-de-leau-distribuee-commune-par-commune'),
  ('trait-de-cote', 'Communes exposées au recul du trait de côte (décret 2026-95)',
   'Ministère chargé de l''environnement', 'Licence Ouverte 2.0',
   'https://www.data.gouv.fr/datasets/liste-des-communes-volontaires-pour-sadapter-au-recul-du-trait-de-cote'),
  ('corine', 'CORINE Land Cover : occupation des sols par commune',
   'Ministère chargé de l''environnement (SDES)', 'Licence Ouverte 2.0',
   'https://www.statistiques.developpement-durable.gouv.fr/');

insert into public.indicators (theme, code, label, unit, definition, source_code)
values
  ('construction', 'permits', 'Autorisations créant des logements', 'autorisations par an',
   'Permis de construire et autres autorisations d''urbanisme qui créent au moins un logement, comptés l''année de leur autorisation, hors autorisations annulées.',
   'sitadel'),
  ('construction', 'dwellings', 'Logements autorisés', 'logements par an',
   'Logements créés par les autorisations de l''année. Une autorisation n''est pas un logement achevé.',
   'sitadel'),
  ('construction', 'houses', 'Logements individuels autorisés', 'logements par an',
   'Logements autorisés de type individuel (maisons).', 'sitadel'),
  ('construction', 'flats', 'Logements collectifs autorisés', 'logements par an',
   'Logements autorisés de type collectif, résidences comprises.', 'sitadel'),
  ('construction', 'started_dwellings', 'Logements autorisés et commencés', 'logements',
   'Parmi les logements autorisés dans l''année, ceux dont le chantier est déclaré ouvert ou achevé. Déclaration du titulaire, souvent tardive : un minimum, surtout pour les années récentes.',
   'sitadel'),
  ('social_housing', 'social_dwellings', 'Logements sociaux', 'logements',
   'Logements des bailleurs sociaux au 1er janvier. La part du parc social se calcule avec les logements du recensement.',
   'rpls'),
  ('social_housing', 'houses', 'Logements sociaux individuels', 'logements',
   'Logements sociaux de type individuel ; les autres sont collectifs ou étudiants.', 'rpls'),
  ('social_housing', 'in_priority_districts', 'Logements sociaux en quartier prioritaire',
   'logements', 'Logements sociaux situés dans un quartier prioritaire de la politique de la ville.',
   'rpls'),
  ('social_housing', 'built_since_2015', 'Logements sociaux construits depuis 2015', 'logements',
   'Logements sociaux dont l''année de construction est 2015 ou après.', 'rpls'),
  ('social_housing', 'with_energy_label', 'Logements sociaux avec une étiquette énergie',
   'logements',
   'Logements dont le DPE est renseigné : le dénominateur des étiquettes. Le DPE manque pour une partie du parc, et presque partout à La Réunion.',
   'rpls'),
  ('social_housing', 'energy_label_e_f_g', 'Logements sociaux classés E, F ou G', 'logements',
   'Logements sociaux dont l''étiquette énergie est E, F ou G, parmi ceux dont le DPE est renseigné.',
   'rpls'),
  ('high_schools', 'schools', 'Lycées généraux et technologiques', 'lycées',
   'Lycées publics et privés sous contrat qui présentent des candidats au baccalauréat général ou technologique.',
   'lycees-gt-va'),
  ('high_schools', 'public_schools', 'Lycées publics', 'lycées', 'Lycées du secteur public.',
   'lycees-gt-va'),
  ('high_schools', 'candidates', 'Candidats présents au baccalauréat', 'candidats',
   'Élèves présents aux épreuves du baccalauréat général ou technologique.', 'lycees-gt-va'),
  ('high_schools', 'pass_rate', 'Taux de réussite au baccalauréat', '%',
   'Taux de réussite des lycées de la commune, pondéré par leurs candidats.', 'lycees-gt-va'),
  ('high_schools', 'value_added', 'Valeur ajoutée du taux de réussite', 'points',
   'Écart entre le taux de réussite et celui attendu compte tenu des élèves accueillis, pondéré par les candidats. Zéro : résultat conforme à l''attendu.',
   'lycees-gt-va'),
  ('water', 'networks', 'Réseaux de distribution d''eau', 'réseaux',
   'Unités de distribution qui desservent la commune.', 'eau-potable'),
  ('water', 'samples', 'Prélèvements de contrôle sanitaire', 'prélèvements par an',
   'Prélèvements du contrôle sanitaire faits dans l''année sur les réseaux qui desservent la commune, dans la commune ou ailleurs sur le réseau.',
   'eau-potable'),
  ('water', 'bacteriological_failures', 'Prélèvements non conformes en bactériologie',
   'prélèvements par an',
   'Prélèvements qui dépassent une limite de qualité bactériologique.', 'eau-potable'),
  ('water', 'chemical_failures', 'Prélèvements non conformes en chimie', 'prélèvements par an',
   'Prélèvements qui dépassent une limite de qualité physico-chimique.', 'eau-potable'),
  ('water', 'chemical_derogations', 'Prélèvements sous dérogation', 'prélèvements par an',
   'Prélèvements qui dépassent une limite physico-chimique couverte par une dérogation.',
   'eau-potable'),
  ('coastline', 'erosion_listed', 'Commune exposée au recul du trait de côte', 'oui ou non',
   'La commune figure sur la liste du décret 2026-95 : elle doit adapter son urbanisme à l''érosion du littoral. La liste ne mesure pas le recul.',
   'trait-de-cote'),
  ('coastline', 'listed_since', 'Année d''inscription', 'année',
   'Année du premier décret qui a inscrit la commune sur la liste. Vide si elle n''y figure pas.',
   'trait-de-cote'),
  ('land_cover', 'artificial_ha', 'Territoires artificialisés', 'ha',
   'Surface des zones urbanisées, industrielles, commerciales, réseaux, chantiers et espaces verts urbains, d''après CORINE Land Cover 2018. La maille de 25 ha sous-estime le bâti diffus.',
   'corine'),
  ('land_cover', 'agricultural_ha', 'Territoires agricoles', 'ha',
   'Surface des terres arables, cultures permanentes, prairies et zones agricoles hétérogènes.',
   'corine'),
  ('land_cover', 'forest_ha', 'Forêts et milieux semi-naturels', 'ha',
   'Surface des forêts, milieux à végétation arbustive ou herbacée et espaces ouverts.',
   'corine'),
  ('land_cover', 'wetland_ha', 'Zones humides', 'ha',
   'Surface des zones humides intérieures et maritimes.', 'corine'),
  ('land_cover', 'water_ha', 'Surfaces en eau', 'ha',
   'Surface des eaux continentales et maritimes.', 'corine');

-- One row per commune of the COG and year of authorisation, and per level
-- above: a commune without a permission has true zeros.
create table public.construction_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null check (level in ('national', 'region', 'departement', 'commune')),
  code text not null,
  year integer not null,
  permits integer not null check (permits >= 0),
  dwellings integer not null check (dwellings >= 0),
  houses integer not null check (houses >= 0),
  flats integer not null check (flats >= 0),
  started_dwellings integer not null check (started_dwellings between 0 and dwellings),
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);

-- One row per territory of the COG: a commune without social housing has true zeros.
create table public.social_housing_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null
    check (level in ('national', 'region', 'departement', 'commune', 'arrondissement')),
  code text not null,
  year integer not null,
  social_dwellings integer not null check (social_dwellings >= 0),
  houses integer not null check (houses between 0 and social_dwellings),
  in_priority_districts integer not null
    check (in_priority_districts between 0 and social_dwellings),
  built_since_2015 integer not null check (built_since_2015 between 0 and social_dwellings),
  with_energy_label integer not null check (with_energy_label between 0 and social_dwellings),
  energy_label_e_f_g integer not null check (energy_label_e_f_g between 0 and with_energy_label),
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);

-- One row per commune or arrondissement with a high school, and per exam session.
create table public.high_schools_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null check (level in ('commune', 'arrondissement')),
  code text not null,
  year integer not null,
  schools integer not null check (schools > 0),
  public_schools integer not null check (public_schools between 0 and schools),
  candidates integer,
  pass_rate numeric(4, 1) check (pass_rate between 0 and 100),
  value_added numeric(4, 1),
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);

-- One row per commune served by a network of the control file.
create table public.water_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null check (level = 'commune'),
  code text not null,
  year integer not null,
  networks integer not null check (networks > 0),
  samples integer not null check (samples >= 0),
  bacteriological_failures integer not null
    check (bacteriological_failures between 0 and samples),
  chemical_failures integer not null check (chemical_failures between 0 and samples),
  chemical_derogations integer not null check (chemical_derogations between 0 and samples),
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);

-- One row per commune of the COG, listed by the decree or not.
create table public.coastline_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null check (level = 'commune'),
  code text not null,
  year integer not null,
  erosion_listed boolean not null,
  listed_since integer,
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code),
  check (erosion_listed or listed_since is null)
);

-- One row per territory. `year` is the CORINE Land Cover vintage.
create table public.land_cover_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null check (level in ('national', 'region', 'departement', 'commune')),
  code text not null,
  year integer not null,
  artificial_ha numeric(12, 2) not null check (artificial_ha >= 0),
  agricultural_ha numeric(12, 2) not null check (agricultural_ha >= 0),
  forest_ha numeric(12, 2) not null check (forest_ha >= 0),
  wetland_ha numeric(12, 2) not null check (wetland_ha >= 0),
  water_ha numeric(12, 2) not null check (water_ha >= 0),
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);

alter table public.construction_indicators enable row level security;
alter table public.social_housing_indicators enable row level security;
alter table public.high_schools_indicators enable row level security;
alter table public.water_indicators enable row level security;
alter table public.coastline_indicators enable row level security;
alter table public.land_cover_indicators enable row level security;
