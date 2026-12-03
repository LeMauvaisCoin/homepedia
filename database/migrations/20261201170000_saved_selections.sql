create table public.saved_selections (
    id uuid primary key default gen_random_uuid(),
    owner_subject text not null,
    name text not null check (char_length(name) between 1 and 100),
    selection jsonb not null check (jsonb_typeof(selection) = 'object'),
    created_at timestamptz not null default now()
);

create index saved_selections_owner_created_at_idx
    on public.saved_selections (owner_subject, created_at desc, id desc);

alter table public.saved_selections enable row level security;
