-- Dwellings of the commune, the denominator of the burglary rate, LEM-60.

insert into public.indicators (theme, code, label, unit, definition, source_code)
values
  ('crime', 'dwellings', 'Logements de référence', 'logements',
   'Nombre de logements utilisé par le ministère pour le taux de cambriolages, exprimé pour mille logements et non pour mille habitants.',
   'delinquance');

alter table public.crime_indicators add column dwellings integer check (dwellings >= 0);
