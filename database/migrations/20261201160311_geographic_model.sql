-- Geographic model (LEM-17): versioned territories, former commune codes, and
-- the sources, datasets and publications the pipelines publish against.
-- See docs/architecture/0005-modele-geographique-millesime.md.

-- One row per official geographic code (COG) vintage. Territories of two
-- vintages coexist; nothing joins them implicitly.
create table public.geography_versions (
  code text primary key,
  label text not null,
  valid_from date not null,
  is_current boolean not null default false
);

-- At most one current vintage.
create unique index geography_versions_current_idx
  on public.geography_versions (is_current)
  where is_current;

insert into public.geography_versions (code, label, valid_from, is_current)
values ('cog-2025', 'Code officiel géographique 2025', '2025-01-01', true);

-- A code alone does not identify a territory: région 11 and département 11
-- both exist, and a commune code can change meaning between vintages.
alter table public.territories
  add column geography_version text not null default 'cog-2025'
    references public.geography_versions (code),
  -- Municipal arrondissement -> its commune (75111 -> 75056). Arrondissements
  -- are a level of their own so that Paris, Lyon and Marseille are never
  -- counted twice.
  add column parent_code text,
  -- Collectivité à compétences départementales: tells 69D (Rhône) from 69M
  -- (Métropole de Lyon), which share the département code 69.
  add column ctcd_code text,
  add column geometry extensions.geometry(MultiPolygon, 4326);

alter table public.territories
  drop constraint territories_pkey,
  add primary key (geography_version, level, code),
  drop constraint territories_level_check,
  add constraint territories_level_check
    check (level in ('national', 'region', 'departement', 'commune', 'arrondissement')),
  add constraint territories_arrondissement_parent_check
    check ((level = 'arrondissement') = (parent_code is not null));

-- Map viewport (bounding box) and point-in-territory lookups for geocoded
-- rows are the two planned spatial queries; both need a GiST index.
create index territories_geometry_idx
  on public.territories using gist (geometry);

-- Former commune codes (INSEE v_mvt_commune) resolved to the commune that
-- holds them in a vintage. The primary key allows one target per former code:
-- an ambiguous split is left out by the pipeline, not resolved arbitrarily.
create table public.territory_code_aliases (
  geography_version text not null,
  alias_code text not null,
  territory_level text not null default 'commune'
    check (territory_level = 'commune'),
  territory_code text not null,
  effective_date date not null,
  primary key (geography_version, alias_code),
  foreign key (geography_version, territory_level, territory_code)
    references public.territories (geography_version, level, code),
  check (alias_code <> territory_code)
);

-- A code still active in a vintage is never an alias in that vintage: 09277
-- lost territory to 09342 in 1949 but still designates Saint-Ybars.
create function public.reject_active_code_alias() returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if exists (
    select 1
    from public.territories
    where geography_version = new.geography_version
      and level in ('commune', 'arrondissement')
      and code = new.alias_code
  ) then
    raise exception 'code % is active in %: it cannot be an alias',
      new.alias_code, new.geography_version
      using errcode = 'check_violation';
  end if;
  return new;
end;
$$;

create trigger territory_code_aliases_reject_active_code
  before insert or update on public.territory_code_aliases
  for each row execute function public.reject_active_code_alias();

-- A publisher's dataset family, with the same code as in scripts/bronze.
create table public.sources (
  code text primary key,
  name text not null,
  publisher text not null,
  license text not null,
  homepage_url text not null
);

-- One collected version of a source: the files under one bronze prefix.
create table public.datasets (
  id bigint generated always as identity primary key,
  source_code text not null references public.sources (code),
  version text not null,
  bronze_prefix text not null,
  collected_at timestamptz not null,
  unique (source_code, version)
);

-- One release of the indicators of a scope ('sales', 'energy'...). The
-- indicator tables reference a publication; readers follow the published one.
create table public.publications (
  id bigint generated always as identity primary key,
  scope text not null,
  geography_version text not null references public.geography_versions (code),
  status text not null check (status in ('draft', 'published', 'withdrawn')),
  created_at timestamptz not null default now(),
  published_at timestamptz,
  check ((status = 'draft') = (published_at is null))
);

-- One published release per scope: publishing is a single transaction that
-- withdraws the previous release and publishes the validated one.
create unique index publications_published_scope_idx
  on public.publications (scope)
  where status = 'published';

-- The dataset versions a publication was computed from.
create table public.publication_datasets (
  publication_id bigint not null references public.publications (id) on delete cascade,
  dataset_id bigint not null references public.datasets (id),
  primary key (publication_id, dataset_id)
);

-- Only the Python services read these tables, with a role that bypasses RLS.
-- Without a policy, the roles Supabase exposes (anon, authenticated) see nothing.
alter table public.geography_versions enable row level security;
alter table public.territory_code_aliases enable row level security;
alter table public.sources enable row level security;
alter table public.datasets enable row level security;
alter table public.publications enable row level security;
alter table public.publication_datasets enable row level security;
