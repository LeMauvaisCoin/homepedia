-- Addresses per territory (Base Adresse Nationale), LEM-18.

insert into public.sources (code, name, publisher, license, homepage_url)
values
  ('ban', 'Base Adresse Nationale', 'IGN, La Poste, DINUM et les communes',
   'Licence Ouverte 2.0', 'https://adresse.data.gouv.fr/donnees-nationales');

insert into public.indicators (theme, code, label, unit, definition, source_code)
values
  ('addresses', 'addresses', 'Adresses', 'adresses',
   'Adresses de la Base Adresse Nationale, chacune comptée une fois.', 'ban'),
  ('addresses', 'streets', 'Voies et lieux-dits', 'voies',
   'Voies et lieux-dits qui portent au moins une adresse. Une voie à cheval sur deux arrondissements compte dans chacun.',
   'ban'),
  ('addresses', 'certified_addresses', 'Adresses certifiées par la commune', 'adresses',
   'Adresses que la commune a certifiées dans sa Base Adresse Locale. La part certifiée mesure la fiabilité de l''adressage.',
   'ban');

-- One row per territory. `year` is the year of the file.
create table public.addresses_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null
    check (level in ('national', 'region', 'departement', 'commune', 'arrondissement')),
  code text not null,
  year integer not null,
  addresses integer not null check (addresses >= 0),
  streets integer not null check (streets >= 0),
  certified_addresses integer not null check (certified_addresses >= 0),
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);
