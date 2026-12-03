# PostgreSQL with PostGIS from the PGDG packages. The official image runs on
# arm64 and amd64; `postgis/postgis` is amd64 only and creates the extension in
# `public`, where the migrations do not expect it.
FROM postgres:17

RUN apt-get update \
  && apt-get install --yes --no-install-recommends postgresql-17-postgis-3 \
  && rm -rf /var/lib/apt/lists/*

COPY init.sql /docker-entrypoint-initdb.d/
