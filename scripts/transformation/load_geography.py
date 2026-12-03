# /// script
# requires-python = ">=3.13"
# dependencies = ["boto3==1.40.70", "psycopg[binary]==3.3.5", "pyarrow==22.0.0"]
# ///
"""LEM-19: publish the COG 2025 geography the jobs and the database rely on.

Run with `uv run --env-file .env scripts/transformation/load_geography.py`. Reads the
bronze COG tables and Etalab contours from R2, then:

- writes `silver/cog/2025/codes.parquet` to R2: every commune code a source
  may carry (current, municipal arrondissement, former) and its territory;
- when `DATABASE_URL` is set, loads `territories` and
  `territory_code_aliases` of the `cog-2025` vintage. Safe to run again.
"""

import csv
import gzip
import io
import json
import os
import sys
from collections import defaultdict

import psycopg
import pyarrow as pa
import pyarrow.parquet as pq
from botocore.client import BaseClient
from storage import BUCKET, CODES_KEY, VINTAGE, r2

COG = "raw/insee-cog-2025/2025"
CONTOURS = "raw/etalab-contours-administratifs/20260504"
CODES_COLUMNS = (
    "source_code",
    "territory_level",
    "territory_code",
    "commune_code",
    "departement_code",
    "region_code",
    "restored_on",
)
Row = dict[str, str]
Aliases = dict[str, tuple[str, str]]


def resolve_aliases(
    active: set[str], movements: list[Row], parents: dict[str, str] | None = None
) -> Aliases:
    """Former commune code -> (current commune, date of its last movement).

    Movements are replayed in chronological order. A code still active is never
    an alias, and a code split into several communes on one day stays
    unresolved rather than assigned to one of them, unless `parents` settles
    it: the commune the COG gives a delegated or associated commune today
    (60455 went to 60054, which was split in 2024: the COG says 60694).
    """
    by_date: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for row in movements:
        if row["TYPECOM_AV"] == "COM" and row["TYPECOM_AP"] == "COM":
            by_date[row["DATE_EFF"]][row["COM_AV"]].add(row["COM_AP"])

    targets: dict[str, tuple[str | None, str]] = {}
    for date in sorted(by_date):
        step = {
            source: next(iter(after)) if len(after) == 1 else None
            for source, after in by_date[date].items()
            if after != {source}
        }
        # Fold the chains of one day: 49144 -> 44225 -> 44180 on 2018-01-01.
        folded: dict[str, str | None] = {}
        for source in step:
            current: str | None = source
            seen: set[str] = set()
            while current is not None and current in step:
                if current in seen:
                    current = None
                    break
                seen.add(current)
                current = step[current]
            folded[source] = current
        for code, (target, _) in list(targets.items()):
            if target in folded:
                targets[code] = (folded[target], date)
        targets |= {source: (target, date) for source, target in folded.items()}

    for code, (target, date) in list(targets.items()):
        if target not in active and code in (parents or {}):
            targets[code] = (parents[code], date)
    return {
        code: (target, date)
        for code, (target, date) in targets.items()
        if code not in active and target in active
    }


def restorations(active: set[str], movements: list[Row]) -> dict[str, str]:
    """Active commune -> date it was last restored out of another (movement 21).

    Before that date it was part of the other commune: a source that lists it
    for an earlier year has nothing to say about it.
    """
    restored: dict[str, str] = {}
    for row in movements:
        code = row["COM_AP"]
        if (
            row["MOD"] == "21"
            and row["TYPECOM_AV"] == row["TYPECOM_AP"] == "COM"
            and code != row["COM_AV"]
            and code in active
        ):
            restored[code] = max(row["DATE_EFF"], restored.get(code, ""))
    return restored


def rows_of(s3: BaseClient, name: str) -> list[Row]:
    body = s3.get_object(Bucket=BUCKET, Key=f"{COG}/{name}.csv")["Body"].read()
    return list(csv.DictReader(io.StringIO(body.decode("utf-8"))))


def contours_of(s3: BaseClient, name: str) -> dict[str, str]:
    """GeoJSON geometry of each territory of a contour file, by code."""
    body = s3.get_object(Bucket=BUCKET, Key=f"{CONTOURS}/{name}-100m.geojson.gz")["Body"].read()
    features = json.loads(gzip.decompress(body))["features"]
    return {f["properties"]["code"]: json.dumps(f["geometry"]) for f in features}


def write_codes(
    s3: BaseClient, communes: dict[str, Row], aliases: Aliases, restored: dict[str, str]
) -> int:
    """One row per code a source may carry, resolved to its territory."""
    codes: list[tuple[str | None, ...]] = []
    for code, row in communes.items():
        commune = communes[row["COMPARENT"]] if row["TYPECOM"] == "ARM" else row
        level = "arrondissement" if row["TYPECOM"] == "ARM" else "commune"
        codes.append(
            (code, level, code, commune["COM"], commune["DEP"], commune["REG"], restored.get(code))
        )
    for code, (target, _) in aliases.items():
        commune = communes[target]
        codes.append((code, "commune", target, target, commune["DEP"], commune["REG"], None))
    buffer = io.BytesIO()
    columns = {
        name: pa.array(values, pa.string())
        for name, values in zip(CODES_COLUMNS, zip(*codes, strict=True), strict=True)
    }
    pq.write_table(pa.table(columns), buffer)
    s3.put_object(Bucket=BUCKET, Key=CODES_KEY, Body=buffer.getvalue())
    return len(codes)


UPSERT = """
insert into public.territories
  (geography_version, level, code, name, department_code, region_code, parent_code, ctcd_code,
   geometry, centroid)
select %s, %s, %s, %s, %s, %s, %s, %s, shape, extensions.st_pointonsurface(shape)
from (
  select extensions.st_multi(extensions.st_setsrid(extensions.st_geomfromgeojson(%s), 4326))
    as shape
) as contour
on conflict (geography_version, level, code) do update set
  name = excluded.name, department_code = excluded.department_code,
  region_code = excluded.region_code, parent_code = excluded.parent_code,
  ctcd_code = excluded.ctcd_code, geometry = excluded.geometry, centroid = excluded.centroid
"""

# The national row has no contour: its point is the centre of the mainland
# régions (codes 11 and above; 01 to 06 are overseas).
NATIONAL = """
insert into public.territories (geography_version, level, code, name, centroid)
select %s, 'national', 'FR', 'France', extensions.st_centroid(extensions.st_collect(centroid))
from public.territories
where geography_version = %s and level = 'region' and code >= '11'
on conflict (geography_version, level, code) do update set centroid = excluded.centroid
"""


def load(s3: BaseClient, url: str, communes: dict[str, Row], aliases: Aliases) -> list[str]:
    """Upsert the vintage; return the territories left out for lack of a contour."""
    territories: list[tuple[str, str, str, str | None, str | None, str | None, str | None]] = [
        ("region", row["REG"], row["LIBELLE"], None, row["REG"], None, None)
        for row in rows_of(s3, "v_region_2025")
    ]
    territories += [
        ("departement", row["DEP"], row["LIBELLE"], row["DEP"], row["REG"], None, None)
        for row in rows_of(s3, "v_departement_2025")
    ]
    for code, row in communes.items():
        parent = communes[row["COMPARENT"]] if row["TYPECOM"] == "ARM" else row
        level = "arrondissement" if row["TYPECOM"] == "ARM" else "commune"
        parent_code = parent["COM"] if level == "arrondissement" else None
        territories.append(
            (level, code, row["LIBELLE"], parent["DEP"], parent["REG"], parent_code, parent["CTCD"])
        )
    municipal = contours_of(s3, "communes")
    shapes = {
        "region": contours_of(s3, "regions"),
        "departement": contours_of(s3, "departements"),
        "commune": municipal,
        "arrondissement": municipal,
    }
    drawn = [t for t in territories if t[1] in shapes[t[0]]]
    with psycopg.connect(url) as database, database.cursor() as cursor:
        cursor.executemany(UPSERT, [(VINTAGE, *t, shapes[t[0]][t[1]]) for t in drawn])
        cursor.execute(NATIONAL, (VINTAGE, VINTAGE))
        cursor.execute(
            "delete from public.territory_code_aliases where geography_version = %s", (VINTAGE,)
        )
        cursor.executemany(
            "insert into public.territory_code_aliases"
            " (geography_version, alias_code, territory_code, effective_date)"
            " values (%s, %s, %s, %s)",
            [(VINTAGE, code, target, date) for code, (target, date) in aliases.items()],
        )
    return [f"{t[0]} {t[1]}" for t in territories if t[1] not in shapes[t[0]]]


def main() -> None:
    s3 = r2()
    rows = rows_of(s3, "v_commune_2025")
    communes = {row["COM"]: row for row in rows if row["TYPECOM"] in ("COM", "ARM")}
    active = {code for code, row in communes.items() if row["TYPECOM"] == "COM"}
    # A delegated commune may keep the code of the commune that holds it: only the others.
    parents = {row["COM"]: row["COMPARENT"] for row in rows if row["TYPECOM"] in ("COMD", "COMA")}
    movements = rows_of(s3, "v_mvt_commune_2025")
    aliases = resolve_aliases(active, movements, parents)
    restored = restorations(active, movements)
    lines = [f"{write_codes(s3, communes, aliases, restored)} codes written to {CODES_KEY}"]
    url = os.environ.get("DATABASE_URL")
    if url:
        missing = load(s3, url, communes, aliases)
        lines.append(f"{len(communes)} communes and arrondissements, {len(aliases)} aliases loaded")
        lines.append(f"{len(missing)} territories without a contour, left out: {missing[:10]}")
    else:
        lines.append("DATABASE_URL is not set: database not loaded")
    sys.stdout.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
