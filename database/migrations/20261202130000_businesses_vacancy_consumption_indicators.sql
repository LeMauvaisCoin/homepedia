-- Businesses and their creations (INSEE), vacant private dwellings (LOVAC) and
-- residential energy consumption (Agence ORE), LEM-18.

insert into public.sources (code, name, publisher, license, homepage_url)
values
  ('insee-side-stocks', 'Stocks d''unités légales et d''établissements', 'INSEE',
   'Licence Ouverte 2.0', 'https://catalogue-donnees.insee.fr/fr/catalogue/recherche/DS_SIDE_STOCKS_COM'),
  ('insee-side-crea', 'Créations d''entreprises et d''établissements', 'INSEE',
   'Licence Ouverte 2.0', 'https://catalogue-donnees.insee.fr/fr/catalogue/recherche/DS_SIDE_CREA_COM'),
  ('lovac', 'LOVAC : logements vacants du parc privé', 'Cerema, pour la DGALN',
   'Licence Ouverte 2.0', 'https://www.data.gouv.fr/datasets/logements-vacants-du-parc-prive-en-france-et-par-commune-departement-region'),
  ('ore', 'Consommation annuelle d''électricité et de gaz par commune', 'Agence ORE',
   'Licence Ouverte 2.0', 'https://www.data.gouv.fr/datasets/65f1185fd7321d8e647ba548');

insert into public.indicators (theme, code, label, unit, definition, source_code)
values
  ('businesses', 'legal_units', 'Unités légales', 'unités légales',
   'Entreprises et autres unités légales actives au 31 décembre, hors agriculture. Vide quand l''INSEE regroupe la commune avec une voisine.',
   'insee-side-stocks'),
  ('businesses', 'establishments', 'Établissements', 'établissements',
   'Établissements actifs au 31 décembre, hors agriculture. Un nombre par commune, pas une localisation.',
   'insee-side-stocks'),
  ('businesses', 'industry', 'Établissements : industrie', 'établissements',
   'Industrie manufacturière, industries extractives et autres.', 'insee-side-stocks'),
  ('businesses', 'construction', 'Établissements : construction', 'établissements',
   'Établissements du secteur de la construction.', 'insee-side-stocks'),
  ('businesses', 'trade_transport_hospitality',
   'Établissements : commerce, transports, hébergement et restauration', 'établissements',
   'Commerce de gros et de détail, transports, hébergement et restauration.',
   'insee-side-stocks'),
  ('businesses', 'information_communication', 'Établissements : information et communication',
   'établissements', 'Établissements du secteur de l''information et de la communication.',
   'insee-side-stocks'),
  ('businesses', 'finance_insurance', 'Établissements : finance et assurance', 'établissements',
   'Activités financières et d''assurance.', 'insee-side-stocks'),
  ('businesses', 'real_estate', 'Établissements : immobilier', 'établissements',
   'Activités immobilières.', 'insee-side-stocks'),
  ('businesses', 'business_services', 'Établissements : services aux entreprises',
   'établissements',
   'Activités spécialisées, scientifiques et techniques, services administratifs et de soutien.',
   'insee-side-stocks'),
  ('businesses', 'public_education_health',
   'Établissements : administration, enseignement, santé et action sociale', 'établissements',
   'Administration publique, enseignement, santé humaine et action sociale.',
   'insee-side-stocks'),
  ('businesses', 'other_services', 'Établissements : autres services', 'établissements',
   'Autres activités de services.', 'insee-side-stocks'),
  ('business_creations', 'business_creations', 'Créations d''entreprises', 'créations par an',
   'Nouvelles unités légales enregistrées dans l''année, micro-entrepreneurs compris.',
   'insee-side-crea'),
  ('business_creations', 'sole_proprietor_creations', 'Créations d''entreprises individuelles',
   'créations par an',
   'Créations sous forme d''entreprise individuelle, micro-entrepreneurs compris.',
   'insee-side-crea'),
  ('business_creations', 'establishment_creations', 'Créations d''établissements',
   'créations par an', 'Nouveaux établissements enregistrés dans l''année.', 'insee-side-crea'),
  ('vacancy', 'private_dwellings', 'Logements du parc privé', 'logements',
   'Logements du parc privé d''après les fichiers fonciers. Le millésime N décrit le 1er janvier N-1. Vide sous secret statistique, et pour le dernier millésime.',
   'lovac'),
  ('vacancy', 'vacant_dwellings', 'Logements vacants du parc privé', 'logements',
   'Logements privés vacants au 1er janvier de l''année qui précède le millésime. Vide sous secret statistique.',
   'lovac'),
  ('vacancy', 'long_vacant_dwellings', 'Logements vacants depuis plus de deux ans', 'logements',
   'Logements privés vacants depuis plus de deux ans : la vacance structurelle. Vide sous secret statistique.',
   'lovac'),
  ('consumption', 'electricity_sites', 'Points de livraison d''électricité résidentiels',
   'sites', 'Nombre de sites résidentiels alimentés en électricité.', 'ore'),
  ('consumption', 'electricity_mwh', 'Consommation résidentielle d''électricité', 'MWh par an',
   'Électricité consommée par le secteur résidentiel, hors mailles tenues secrètes.', 'ore'),
  ('consumption', 'electricity_withheld_cells', 'Mailles d''électricité tenues secrètes',
   'mailles',
   'Nombre de mailles dont la consommation est tenue secrète : la valeur publiée est un minimum.',
   'ore'),
  ('consumption', 'gas_sites', 'Points de livraison de gaz résidentiels', 'sites',
   'Nombre de sites résidentiels alimentés en gaz. Vide si la commune n''est pas desservie.',
   'ore'),
  ('consumption', 'gas_mwh', 'Consommation résidentielle de gaz', 'MWh par an',
   'Gaz consommé par le secteur résidentiel, hors mailles tenues secrètes. Vide si la commune n''est pas desservie.',
   'ore'),
  ('consumption', 'gas_withheld_cells', 'Mailles de gaz tenues secrètes', 'mailles',
   'Nombre de mailles dont la consommation est tenue secrète. Vide si la commune n''est pas desservie.',
   'ore');

-- One row per territory and year, every level published by INSEE. A null
-- count is merged by INSEE into a neighbouring commune.
create table public.businesses_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null
    check (level in ('national', 'region', 'departement', 'commune', 'arrondissement')),
  code text not null,
  year integer not null,
  legal_units integer check (legal_units >= 0),
  establishments integer check (establishments >= 0),
  industry integer,
  construction integer,
  trade_transport_hospitality integer,
  information_communication integer,
  finance_insurance integer,
  real_estate integer,
  business_services integer,
  public_education_health integer,
  other_services integer,
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);

create table public.business_creations_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null
    check (level in ('national', 'region', 'departement', 'commune', 'arrondissement')),
  code text not null,
  year integer not null,
  business_creations integer check (business_creations >= 0),
  sole_proprietor_creations integer check (sole_proprietor_creations >= 0),
  establishment_creations integer check (establishment_creations >= 0),
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);

-- One row per commune or arrondissement and vintage. A null count is under
-- statistical secrecy, or the dwelling stock of the last vintage. No level
-- above the commune: secrecy would make the sums too low.
create table public.vacancy_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null check (level in ('commune', 'arrondissement')),
  code text not null,
  year integer not null,
  private_dwellings integer check (private_dwellings >= 0),
  vacant_dwellings integer check (vacant_dwellings >= 0),
  long_vacant_dwellings integer check (long_vacant_dwellings >= 0),
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);

-- One row per commune and year. The columns of an energy are all null when
-- the commune is not served; a served commune has its count of withheld cells.
create table public.consumption_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null check (level = 'commune'),
  code text not null,
  year integer not null,
  electricity_sites integer,
  electricity_mwh numeric(14, 3) check (electricity_mwh >= 0),
  electricity_withheld_cells integer,
  gas_sites integer,
  gas_mwh numeric(14, 3) check (gas_mwh >= 0),
  gas_withheld_cells integer,
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);

alter table public.businesses_indicators enable row level security;
alter table public.business_creations_indicators enable row level security;
alter table public.vacancy_indicators enable row level security;
alter table public.consumption_indicators enable row level security;
