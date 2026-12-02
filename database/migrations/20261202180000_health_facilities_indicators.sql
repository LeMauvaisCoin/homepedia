-- Health and care establishments per territory (FINESS), LEM-18.

insert into public.sources (code, name, publisher, license, homepage_url)
values
  ('finess', 'FINESS : fichier national des établissements sanitaires et sociaux',
   'Ministère de la Santé', 'Licence Ouverte 2.0',
   'https://www.data.gouv.fr/datasets/finess-extraction-du-fichier-des-etablissements');

insert into public.indicators (theme, code, label, unit, definition, source_code)
values
  ('health_facilities', 'establishments', 'Établissements sanitaires et sociaux',
   'établissements',
   'Établissements ouverts inscrits au répertoire FINESS, toutes catégories : santé, médico-social, social et formation.',
   'finess'),
  ('health_facilities', 'hospitals', 'Hôpitaux publics', 'établissements',
   'Centres hospitaliers régionaux, centres hospitaliers et hôpitaux locaux. Un hôpital compte un établissement par site.',
   'finess'),
  ('health_facilities', 'pharmacies', 'Pharmacies d''officine', 'établissements',
   'Pharmacies d''officine, hors pharmacies mutualistes et minières.', 'finess'),
  ('health_facilities', 'laboratories', 'Laboratoires de biologie médicale', 'établissements',
   'Sites de laboratoires de biologie médicale.', 'finess'),
  ('health_facilities', 'health_centres', 'Centres de santé et dispensaires', 'établissements',
   'Centres de santé, dispensaires et centres de soins.', 'finess'),
  ('health_facilities', 'elderly_homes', 'Hébergements pour personnes âgées', 'établissements',
   'Établissements d''hébergement pour personnes âgées : EHPAD, résidences autonomie et autres EHPA.',
   'finess');

-- One row per territory with at least one establishment. `year` is the year
-- of the file. A territory without a row has no establishment in FINESS.
create table public.health_facilities_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null
    check (level in ('national', 'region', 'departement', 'commune', 'arrondissement')),
  code text not null,
  year integer not null,
  establishments integer not null check (establishments >= 0),
  hospitals integer not null check (hospitals >= 0),
  pharmacies integer not null check (pharmacies >= 0),
  laboratories integer not null check (laboratories >= 0),
  health_centres integer not null check (health_centres >= 0),
  elderly_homes integer not null check (elderly_homes >= 0),
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);
