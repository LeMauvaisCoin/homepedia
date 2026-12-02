-- Energy labels of dwellings (ADEME DPE of existing dwellings), LEM-18.

insert into public.sources (code, name, publisher, license, homepage_url)
values (
  'dpe',
  'DPE des logements existants (depuis juillet 2021)',
  'ADEME',
  'Licence Ouverte 2.0',
  'https://data.ademe.fr/datasets/dpe03existant'
);

insert into public.indicators (theme, code, label, unit, definition, source_code)
values
  ('energy', 'diagnoses', 'Logements diagnostiqués', 'diagnostics',
   'Diagnostics de performance énergétique de maisons et d''appartements établis depuis juillet 2021. Le parc diagnostiqué, pas tout le parc : un DPE est fait à la vente ou à la location.',
   'dpe'),
  ('energy', 'label_a', 'Étiquette A', 'diagnostics', 'Diagnostics classés A.', 'dpe'),
  ('energy', 'label_b', 'Étiquette B', 'diagnostics', 'Diagnostics classés B.', 'dpe'),
  ('energy', 'label_c', 'Étiquette C', 'diagnostics', 'Diagnostics classés C.', 'dpe'),
  ('energy', 'label_d', 'Étiquette D', 'diagnostics', 'Diagnostics classés D.', 'dpe'),
  ('energy', 'label_e', 'Étiquette E', 'diagnostics', 'Diagnostics classés E.', 'dpe'),
  ('energy', 'label_f', 'Étiquette F', 'diagnostics',
   'Diagnostics classés F, passoires énergétiques.', 'dpe'),
  ('energy', 'label_g', 'Étiquette G', 'diagnostics',
   'Diagnostics classés G, passoires énergétiques.', 'dpe'),
  ('energy', 'median_primary_energy_m2', 'Consommation médiane d''énergie primaire',
   'kWh/m²/an',
   'Médiane de la consommation conventionnelle des cinq usages, en énergie primaire. Non publiée sous 5 diagnostics.',
   'dpe');

-- One row per territory and dwelling type that has diagnoses. `year` is the
-- year of the extract: the counts cumulate every diagnosis since July 2021.
create table public.energy_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null,
  code text not null,
  year integer not null,
  dwelling_type text not null check (dwelling_type in ('Maison', 'Appartement')),
  diagnoses integer not null check (diagnoses > 0),
  label_a integer not null,
  label_b integer not null,
  label_c integer not null,
  label_d integer not null,
  label_e integer not null,
  label_f integer not null,
  label_g integer not null,
  median_primary_energy_m2 numeric(7, 1),
  primary key (publication_id, level, code, year, dwelling_type),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code),
  check (label_a + label_b + label_c + label_d + label_e + label_f + label_g = diagnoses),
  -- Publication threshold: a median needs 5 diagnoses.
  check (median_primary_energy_m2 is null or diagnoses >= 5)
);

alter table public.energy_indicators enable row level security;
