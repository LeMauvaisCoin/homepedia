-- INSEE themes (LEM-18): income (Filosofi), population, employment and housing
-- (census), facilities (BPE). One table per theme, one row per territory and
-- year, one column per indicator defined in `indicators`.

insert into public.sources (code, name, publisher, license, homepage_url)
values
  ('insee-filosofi', 'Filosofi : revenus, pauvreté et niveau de vie', 'INSEE',
   'Licence Ouverte 2.0', 'https://catalogue-donnees.insee.fr/fr/catalogue/recherche/DS_FILOSOFI_CC'),
  ('insee-rp-population', 'Recensement de la population : population', 'INSEE',
   'Licence Ouverte 2.0', 'https://catalogue-donnees.insee.fr/fr/catalogue/recherche/DS_RP_POPULATION_PRINC'),
  ('insee-rp-emploi', 'Recensement de la population : emploi', 'INSEE',
   'Licence Ouverte 2.0', 'https://catalogue-donnees.insee.fr/fr/catalogue/recherche/DS_RP_EMPLOI_LR_PRINC'),
  ('insee-rp-logement', 'Recensement de la population : logement', 'INSEE',
   'Licence Ouverte 2.0', 'https://catalogue-donnees.insee.fr/fr/catalogue/recherche/DS_RP_LOGEMENT_PRINC'),
  ('insee-bpe', 'Base permanente des équipements', 'INSEE',
   'Licence Ouverte 2.0', 'https://catalogue-donnees.insee.fr/fr/catalogue/recherche/DS_BPE');

insert into public.indicators (theme, code, label, unit, definition, source_code)
values
  ('income', 'median_living_standard', 'Niveau de vie médian', '€ par an',
   'Revenu disponible du ménage divisé par ses unités de consommation ; la moitié des habitants vit avec moins. Vide sous secret statistique.',
   'insee-filosofi'),
  ('income', 'poverty_rate', 'Taux de pauvreté', '%',
   'Part des habitants dont le niveau de vie est inférieur à 60 % du niveau de vie médian national. Vide sous secret statistique.',
   'insee-filosofi'),
  ('population', 'population', 'Population', 'habitants',
   'Population municipale au recensement. Estimation pondérée, à arrondir à l''affichage.',
   'insee-rp-population'),
  ('population', 'population_under_15', 'Moins de 15 ans', 'habitants',
   'Habitants de moins de 15 ans.', 'insee-rp-population'),
  ('population', 'population_15_24', '15 à 24 ans', 'habitants',
   'Habitants de 15 à 24 ans.', 'insee-rp-population'),
  ('population', 'population_25_39', '25 à 39 ans', 'habitants',
   'Habitants de 25 à 39 ans.', 'insee-rp-population'),
  ('population', 'population_40_54', '40 à 54 ans', 'habitants',
   'Habitants de 40 à 54 ans.', 'insee-rp-population'),
  ('population', 'population_55_64', '55 à 64 ans', 'habitants',
   'Habitants de 55 à 64 ans.', 'insee-rp-population'),
  ('population', 'population_65_79', '65 à 79 ans', 'habitants',
   'Habitants de 65 à 79 ans.', 'insee-rp-population'),
  ('population', 'population_80_plus', '80 ans et plus', 'habitants',
   'Habitants de 80 ans et plus.', 'insee-rp-population'),
  ('employment', 'population_15_64', 'Population de 15 à 64 ans', 'habitants',
   'Habitants en âge de travailler, de 15 à 64 ans.', 'insee-rp-emploi'),
  ('employment', 'active_15_64', 'Actifs de 15 à 64 ans', 'habitants',
   'Habitants de 15 à 64 ans en emploi ou au chômage, au sens du recensement.',
   'insee-rp-emploi'),
  ('employment', 'employed_15_64', 'Actifs occupés de 15 à 64 ans', 'habitants',
   'Habitants de 15 à 64 ans qui déclarent avoir un emploi.', 'insee-rp-emploi'),
  ('employment', 'unemployed_15_64', 'Chômeurs de 15 à 64 ans', 'habitants',
   'Habitants de 15 à 64 ans qui se déclarent au chômage. Chômage au sens du recensement, plus large que celui du BIT.',
   'insee-rp-emploi'),
  ('housing', 'dwellings', 'Logements', 'logements',
   'Ensemble des logements : résidences principales, secondaires, occasionnels et vacants.',
   'insee-rp-logement'),
  ('housing', 'main_residences', 'Résidences principales', 'logements',
   'Logements occupés de façon habituelle par un ménage.', 'insee-rp-logement'),
  ('housing', 'secondary_residences', 'Résidences secondaires', 'logements',
   'Résidences secondaires et logements occasionnels.', 'insee-rp-logement'),
  ('housing', 'vacant_dwellings', 'Logements vacants', 'logements',
   'Logements inoccupés à la date du recensement.', 'insee-rp-logement'),
  ('housing', 'houses', 'Maisons', 'logements',
   'Logements de type maison, toutes occupations confondues.', 'insee-rp-logement'),
  ('housing', 'flats', 'Appartements', 'logements',
   'Logements de type appartement, toutes occupations confondues.', 'insee-rp-logement'),
  ('housing', 'owner_occupied', 'Résidences principales de propriétaires', 'logements',
   'Résidences principales occupées par leur propriétaire.', 'insee-rp-logement'),
  ('housing', 'rented', 'Résidences principales louées', 'logements',
   'Résidences principales occupées par un locataire, parc privé et social.',
   'insee-rp-logement'),
  ('housing', 'social_rented', 'Résidences principales louées en HLM', 'logements',
   'Résidences principales louées vides dans le parc social.', 'insee-rp-logement'),
  ('facilities', 'facilities', 'Équipements', 'équipements',
   'Ensemble des équipements et services recensés par la BPE. Un nombre, pas une capacité ni une qualité.',
   'insee-bpe'),
  ('facilities', 'services', 'Services aux particuliers', 'équipements',
   'Services publics, banques, poste, artisans du bâtiment, réparation automobile, coiffure, restaurants.',
   'insee-bpe'),
  ('facilities', 'shops', 'Commerces', 'équipements',
   'Grandes surfaces, commerces alimentaires et commerces spécialisés.', 'insee-bpe'),
  ('facilities', 'education', 'Enseignement', 'équipements',
   'Écoles, collèges, lycées, enseignement supérieur et formation continue.', 'insee-bpe'),
  ('facilities', 'health', 'Santé et action sociale', 'équipements',
   'Établissements de santé, professionnels libéraux, accueil des personnes âgées, des jeunes enfants et des personnes handicapées.',
   'insee-bpe'),
  ('facilities', 'transport', 'Transports', 'équipements',
   'Gares, aéroports, taxis et autres infrastructures de transport.', 'insee-bpe'),
  ('facilities', 'sports_leisure_culture', 'Sports, loisirs et culture', 'équipements',
   'Équipements sportifs, de loisirs, culturels et socioculturels.', 'insee-bpe'),
  ('facilities', 'tourism', 'Tourisme', 'équipements',
   'Hôtels, campings et autres hébergements touristiques.', 'insee-bpe');

-- A territory without a row is not covered by Filosofi (départements 971, 972,
-- 973 and 976, no national row). A null value is under statistical
-- secrecy.
create table public.income_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null,
  code text not null,
  year integer not null,
  median_living_standard numeric(7, 0),
  poverty_rate numeric(4, 1) check (poverty_rate between 0 and 100),
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);

-- Census counts are weighted estimates, hence not whole numbers. A territory
-- without a row is not covered by the census files (Mayotte).
create table public.population_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null,
  code text not null,
  year integer not null,
  population numeric(11, 2) check (population >= 0),
  population_under_15 numeric(11, 2),
  population_15_24 numeric(11, 2),
  population_25_39 numeric(11, 2),
  population_40_54 numeric(11, 2),
  population_55_64 numeric(11, 2),
  population_65_79 numeric(11, 2),
  population_80_plus numeric(11, 2),
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);

create table public.employment_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null,
  code text not null,
  year integer not null,
  population_15_64 numeric(11, 2) check (population_15_64 >= 0),
  active_15_64 numeric(11, 2),
  employed_15_64 numeric(11, 2),
  unemployed_15_64 numeric(11, 2),
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);

create table public.housing_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null,
  code text not null,
  year integer not null,
  dwellings numeric(11, 2) check (dwellings >= 0),
  main_residences numeric(11, 2),
  secondary_residences numeric(11, 2),
  vacant_dwellings numeric(11, 2),
  houses numeric(11, 2),
  flats numeric(11, 2),
  owner_occupied numeric(11, 2),
  rented numeric(11, 2),
  social_rented numeric(11, 2),
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);

-- Every territory has a row: the BPE lists what exists, so a territory absent
-- from it has no facility and gets true zeros.
create table public.facilities_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null,
  code text not null,
  year integer not null,
  facilities integer not null check (facilities >= 0),
  services integer not null,
  shops integer not null,
  education integer not null,
  health integer not null,
  transport integer not null,
  sports_leisure_culture integer not null,
  tourism integer not null,
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);

alter table public.income_indicators enable row level security;
alter table public.population_indicators enable row level security;
alter table public.employment_indicators enable row level security;
alter table public.housing_indicators enable row level security;
alter table public.facilities_indicators enable row level security;
