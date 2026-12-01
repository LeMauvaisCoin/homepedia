-- Sales indicators (LEM-19): the first theme table, and the catalog that
-- defines every published measure.

insert into public.sources (code, name, publisher, license, homepage_url)
values (
  'dvf',
  'Demandes de valeurs foncières géolocalisées',
  'Etalab, d''après la DGFiP',
  'Licence Ouverte 2.0',
  'https://www.data.gouv.fr/datasets/demandes-de-valeurs-foncieres-geolocalisees'
);

-- One row per published measure: the column `code` of the table `theme`_indicators.
create table public.indicators (
  theme text not null,
  code text not null,
  label text not null,
  unit text not null,
  definition text not null,
  source_code text not null references public.sources (code),
  primary key (theme, code)
);

insert into public.indicators (theme, code, label, unit, definition, source_code)
values
  ('sales', 'sales_count', 'Nombre de ventes', 'ventes',
   'Mutations retenues : une vente ou une VEFA d''un seul logement, sur une seule commune, à prix unique d''au moins 1 000 €, surface de 9 à 1 000 m², prix de 200 à 35 000 €/m².',
   'dvf'),
  ('sales', 'median_price_m2', 'Prix médian au m²', '€/m²',
   'Médiane du prix divisé par la surface bâtie du logement, calculée sur les ventes du territoire. Non publiée sous 5 ventes.',
   'dvf'),
  ('sales', 'q25_price_m2', 'Premier quartile du prix au m²', '€/m²',
   'Un quart des ventes se fait sous ce prix au m². Non publié sous 15 ventes.',
   'dvf'),
  ('sales', 'q75_price_m2', 'Troisième quartile du prix au m²', '€/m²',
   'Un quart des ventes se fait au-dessus de ce prix au m². Non publié sous 15 ventes.',
   'dvf'),
  ('sales', 'median_price', 'Prix médian', '€',
   'Médiane du prix de vente, dépendances comprises. Non publiée sous 5 ventes.',
   'dvf'),
  ('sales', 'median_surface', 'Surface médiane', 'm²',
   'Médiane de la surface bâtie du logement, hors dépendances. Non publiée sous 5 ventes.',
   'dvf');

-- One row per territory, year, dwelling type and sale type that has sales.
-- A territory without a row has no retained sale that year; DVF does not
-- cover départements 57, 67, 68 and 976 at all.
create table public.sales_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null,
  code text not null,
  year integer not null,
  dwelling_type text not null check (dwelling_type in ('Maison', 'Appartement')),
  sale_type text not null check (sale_type in ('Vente', 'VEFA')),
  sales_count integer not null check (sales_count > 0),
  median_price_m2 numeric(8, 2),
  q25_price_m2 numeric(8, 2),
  q75_price_m2 numeric(8, 2),
  median_price numeric(12, 2),
  median_surface numeric(6, 2),
  primary key (publication_id, level, code, year, dwelling_type, sale_type),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code),
  -- Publication thresholds: a median needs 5 sales, quartiles need 15.
  check ((median_price_m2 is null) = (sales_count < 5)),
  check ((q25_price_m2 is null) = (sales_count < 15))
);

alter table public.indicators enable row level security;
alter table public.sales_indicators enable row level security;
