-- Run once, when the data volume is created. The migrations install PostGIS in
-- `extensions` and the API calls its functions without a schema.
create schema extensions;
alter database postgres set search_path = "$user", public, extensions;
