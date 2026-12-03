# /// script
# requires-python = ">=3.13"
# dependencies = ["boto3==1.40.70", "psycopg[binary]==3.3.5", "pyarrow==22.0.0"]
# ///
"""LEM-18: load the zoning of the urban plans into `urban_zones`.

Run with `uv run --env-file .env scripts/transformation/load_zoning.py`, with
`DATABASE_URL` set, after `load_geography.py`. Reads the latest `gpu-zone-urba`
version of the bronze: one GeoJSON file per plan, one feature per zone.

The zones are polygons, not indicators: no Databricks job, PostGIS repairs the
geometries and finds the commune of each zone. One transaction replaces the
published zoning; the previous one is deleted, not kept, because of its size.
"""

import gzip
import json
import os
import sys
from collections.abc import Iterator

import psycopg
from publish_gold import DATASET
from storage import BUCKET, VINTAGE, latest, r2

DATASET_NAME = "gpu-zone-urba"
Zone = tuple[int, str, str, str | None, str, str | None, str]

# A zone is repaired before it is stored: a tenth of the plans carry a
# self-intersecting ring, which PostGIS refuses to locate.
LOAD = """
insert into public.urban_zones
  (publication_id, gid, plan, geography_version, level, commune_code, label, description,
   zone_type, validated_on, geometry)
select %(publication)s, z.gid, z.plan, t.geography_version, t.level, t.code, z.label,
  z.description, z.zone_type, to_date(z.validated_on, 'YYYYMMDD'), z.geometry
from (
  select gid, plan, label, description, zone_type, validated_on,
    extensions.st_multi(extensions.st_collectionextract(extensions.st_makevalid(
      extensions.st_setsrid(extensions.st_geomfromgeojson(geojson), 4326)), 3)) as geometry
  from zones
) z
left join lateral (
  select geography_version, level, code from public.territories
  where geography_version = %(vintage)s and level = 'commune'
    and extensions.st_covers(geometry, extensions.st_pointonsurface(z.geometry))
  order by code limit 1
) t on true
where not extensions.st_isempty(z.geometry)
"""


def zones_of(features: list[dict]) -> Iterator[Zone]:
    """The columns kept from the features of a plan; a zone without a type is left out."""
    for feature in features:
        p = feature["properties"]
        if p["typezone"] and feature["geometry"]:
            yield (
                p["gid"],
                p["idurba"] or p["partition"],
                p["libelle"] or p["typezone"],
                p["libelong"] or None,
                p["typezone"],
                p["datvalid"] or None,
                json.dumps(feature["geometry"]),
            )


def main() -> None:
    s3 = r2()
    keys, version = latest(DATASET_NAME)
    collected_at = s3.head_object(Bucket=BUCKET, Key=keys[0])["LastModified"]
    with psycopg.connect(os.environ["DATABASE_URL"]) as database, database.cursor() as cursor:
        prefix = f"raw/{DATASET_NAME}/{version}/"
        cursor.execute(DATASET, ("gpu-zonage", version, prefix, collected_at))
        (dataset,) = cursor.fetchone()
        cursor.execute("delete from public.publications where scope = 'zoning'")
        cursor.execute(
            "insert into public.publications (scope, geography_version, status, published_at)"
            " values ('zoning', %s, 'published', now()) returning id",
            (VINTAGE,),
        )
        (publication,) = cursor.fetchone()
        cursor.execute(
            "insert into public.publication_datasets (publication_id, dataset_id) values (%s, %s)",
            (publication, dataset),
        )
        cursor.execute(
            "create temporary table zones (gid bigint, plan text, label text, description text,"
            " zone_type text, validated_on text, geojson text) on commit drop"
        )
        read = 0
        with cursor.copy("copy zones from stdin") as copy:
            for key in keys:
                body = s3.get_object(Bucket=BUCKET, Key=key)["Body"].read()
                features = json.loads(gzip.decompress(body))["features"]
                read += len(features)
                for zone in zones_of(features):
                    copy.write_row(zone)
        cursor.execute(LOAD, {"publication": publication, "vintage": VINTAGE})
        loaded = cursor.rowcount
        cursor.execute(
            "select count(*) from public.urban_zones"
            " where publication_id = %s and commune_code is null",
            (publication,),
        )
        (unplaced,) = cursor.fetchone()
    sys.stdout.write(
        f"publication {publication}: {loaded} zones of {len(keys)} plans loaded,"
        f" {read - loaded} left out (no type or no surface), {unplaced} without a commune\n"
    )


if __name__ == "__main__":
    main()
