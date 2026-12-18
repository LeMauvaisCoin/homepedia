# /// script
# requires-python = ">=3.13"
# dependencies = ["boto3==1.40.70", "pymongo[srv]==4.15.3"]
# ///
"""LEM-20: copy the bronze sources that have no single file to R2, from their APIs.

Run with `uv run scripts/ingestion/collect_paged.py [--day YYYYMMDD] <source> ...`, sources
`dpe`, `georisques`, `plu` and `zonage`. Same credentials, key layout and
manifest as `collect_files.py`. Each output already in R2 is skipped, so a rerun
resumes. `dpe:reg-11` or `zonage:DU_75056` collects that partition only.
`--day` sets the day used in the dated keys, to resume an earlier run on a
later day instead of starting a new version.

- `dpe`: ADEME DPE of existing dwellings, a column subset, one gzipped CSV per
  region plus one for the rows without a BAN region.
- `georisques`: Géorisques seismic zoning (`zonage_sismique`) and flood-risk
  territories (`gaspar/tri`) for every commune, fetched in batches of 20 INSEE
  codes as gzipped CSVs (`georisques:sismique` or `georisques:tri`).
- `plu`: the written rules (PDF) of the PLU or PLUi in force in the 101
  département capitals and in the LEM-5 sample.
- `zonage`: the `zone_urba` polygons of the same documents, as gzipped GeoJSON.
"""

import argparse
import csv
import http.client
import io
import json
import re
import time
import urllib.parse
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

from botocore.client import BaseClient
from botocore.exceptions import ClientError
from collect_files import (
    BUCKET,
    TRANSFER,
    Entry,
    GzipReader,
    HashingReader,
    HTTPError,
    IterReader,
    Progress,
    Source,
    client,
    collect,
    collect_entries,
    open_url,
    remote_size,
    report,
)

COG = "https://www.insee.fr/fr/statistiques/fichier/8377162"
DPE = "https://data.ademe.fr/data-fair/api/v1/datasets/dpe03existant/lines"
DPE_COLUMNS = (
    "numero_dpe,date_etablissement_dpe,numero_dpe_remplace,methode_application_dpe,"
    "etiquette_dpe,etiquette_ges,type_batiment,annee_construction,periode_construction,"
    "surface_habitable_logement,type_installation_chauffage,type_energie_n1,"
    "conso_5_usages_par_m2_ep,conso_5_usages_par_m2_ef,emission_ges_5_usages_par_m2,"
    "qualite_isolation_enveloppe,code_insee_ban,code_postal_ban,code_departement_ban,"
    "code_region_ban,nom_commune_ban,identifiant_ban,coordonnee_cartographique_x_ban,"
    "coordonnee_cartographique_y_ban,score_ban"
)
GEORISQUES_SEISMIC = "https://georisques.gouv.fr/api/v1/zonage_sismique"
GEORISQUES_TRI = "https://georisques.gouv.fr/api/v1/gaspar/tri"
GEORISQUES_BATCH = 20
GPU = "https://www.geoportail-urbanisme.gouv.fr/api/document"
WFS = "https://data.geopf.fr/wfs/ows"
# LEM-5 sample: Salers, Ornans, Saint-Pierre (La Réunion), Paris, Strasbourg, Lyon.
LEM_5 = ("15219", "25390", "97416", "75056", "246700488", "200046977")
NEXT = re.compile(r'<([^>]+)>;\s*rel="?next"?')
ATTEMPTS = 5


def fetch(url: str) -> tuple[bytes, dict[str, str]]:
    """Body and headers of a GET, retrying throttling and server errors."""
    for attempt in range(1, ATTEMPTS + 1):
        try:
            with open_url(url) as response:
                return response.read(), dict(response.headers)
        except (OSError, http.client.HTTPException) as error:
            client_error = isinstance(error, HTTPError) and error.status < 500
            if attempt == ATTEMPTS or (client_error and error.status != 429):
                raise
            time.sleep(5 * attempt)
    raise AssertionError


def cog_rows(name: str) -> list[dict[str, str]]:
    body, _ = fetch(f"{COG}/{name}")
    return list(csv.DictReader(io.StringIO(body.decode("utf-8"))))


def store(s3: BaseClient, entry: Entry, chunks: Iterator[bytes]) -> Entry:
    """Upload gzipped chunks to `entry['key']`, or skip when the object exists."""
    stored = remote_size(s3, entry["key"])
    if stored is not None:
        return entry | {"size": stored, "status": "skipped", "gzip": True}
    try:
        reader = HashingReader(IterReader(chunks))
        s3.upload_fileobj(GzipReader(reader), BUCKET, entry["key"], Config=TRANSFER)
    except (OSError, http.client.HTTPException, ClientError, ValueError) as error:
        # ValueError: a page that is not the JSON it should be. One failed file must not
        # stop the run before it writes its manifest.
        return entry | {"status": "failed", "error": f"{type(error).__name__}: {error}"}
    return entry | {
        "size": reader.size,
        "sha256": reader.digest.hexdigest(),
        "status": "uploaded",
        "gzip": True,
    }


def dpe_pages(query: str) -> Iterator[bytes]:
    """CSV pages of one DPE partition, header kept on the first page only."""
    url = f"{DPE}?" + urllib.parse.urlencode(
        {"format": "csv", "size": 10000, "select": DPE_COLUMNS, "qs": query}
    )
    first = True
    while url:
        body, headers = fetch(url)
        yield body if first else body.partition(b"\n")[2]
        first = False
        match = NEXT.search(headers.get("Link", ""))
        url = match.group(1) if match else ""


def dpe(s3: BaseClient, today: str, only: str, progress: Progress | None = None) -> list[Entry]:
    regions = [row["REG"] for row in cog_rows("v_region_2025.csv")]
    parts = [(f"reg-{code}", f'code_region_ban:"{code}"') for code in regions]
    parts.append(("sans-region", "NOT _exists_:code_region_ban"))
    parts = [part for part in parts if only in ("", part[0])]

    def one(part: tuple[str, str]) -> Entry:
        name, query = part
        entry: Entry = {
            "source": "dpe",
            "title": f"DPE logements existants, partition {name}",
            "source_url": f"{DPE}?qs={urllib.parse.quote(query)}",
            "key": f"raw/ademe-dpe03existant/{today}/dpe03existant-{name}.csv.gz",
        }
        return store(s3, entry, dpe_pages(query))

    return collect_entries(one, parts, workers=6, progress=progress)


def georisques_batch(base_url: str, codes: list[str]) -> list[dict]:
    """Fetch every page of a Géorisques endpoint for up to 20 INSEE codes."""
    rows: list[dict] = []
    page = 1
    code_param = ",".join(codes)
    while True:
        url = f"{base_url}?code_insee={code_param}&page={page}&page_size=100"
        body, _ = fetch(url)
        payload = json.loads(body)
        rows.extend(payload.get("data") or [])
        if page >= int(payload.get("total_pages") or 1):
            break
        page += 1
    return rows


def georisques(
    s3: BaseClient, today: str, only: str, progress: Progress | None = None
) -> list[Entry]:
    # Paris is indexed by municipal arrondissement (75101..75120) in zonage_sismique.
    codes = [r["COM"] for r in cog_rows("v_commune_2025.csv") if r["TYPECOM"] in ("COM", "ARM")]
    batches = [codes[i : i + GEORISQUES_BATCH] for i in range(0, len(codes), GEORISQUES_BATCH)]
    targets = [
        (
            "sismique",
            GEORISQUES_SEISMIC,
            f"raw/georisques-zonage-sismique/{today}/zonage-sismique.csv.gz",
            f"Géorisques, zonage sismique de {len(codes)} communes",
            ["code_insee", "libelle_commune", "code_zone", "zone_sismicite"],
            lambda item: [
                item.get("code_insee") or "",
                item.get("libelle_commune") or "",
                item.get("code_zone") or "",
                item.get("zone_sismicite") or "",
            ],
        ),
        (
            "tri",
            GEORISQUES_TRI,
            f"raw/georisques-tri/{today}/tri.csv.gz",
            f"Géorisques, territoires à risque important d'inondation ({len(codes)} communes)",
            [
                "code_insee",
                "libelle_commune",
                "code_national_tri",
                "libelle_tri",
                "date_arrete_national",
                "date_arrete_carte",
                "risques",
            ],
            lambda item: [
                item.get("code_insee") or "",
                item.get("libelle_commune") or "",
                item.get("code_national_tri") or "",
                item.get("libelle_tri") or "",
                item.get("date_arrete_national") or "",
                item.get("date_arrete_carte") or "",
                "|".join(
                    str(r.get("num_risque") or "")
                    for r in (item.get("liste_libelle_risque") or [])
                    if isinstance(r, dict)
                ),
            ],
        ),
    ]
    if only:
        targets = [t for t in targets if t[0] == only]

    def collect_one(
        target: tuple[str, str, str, str, list[str], Callable[[dict], list[str]]],
    ) -> Entry:
        _, base_url, key, title, header, extract = target
        rejected: list[str] = []

        def csv_chunks() -> Iterator[bytes]:
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(header)
            yield buf.getvalue().encode("utf-8")

            def fetch_batch(batch: list[str]) -> bytes:
                try:
                    items = georisques_batch(base_url, batch)
                except (OSError, http.client.HTTPException, ValueError) as error:
                    rejected.append(f"{batch[0]}..{batch[-1]}: {error}")
                    return b""
                out = io.StringIO()
                w = csv.writer(out)
                for item in items:
                    w.writerow(extract(item))
                return out.getvalue().encode("utf-8")

            with ThreadPoolExecutor(max_workers=4) as pool:
                yield from pool.map(fetch_batch, batches)

        entry: Entry = {
            "source": "georisques",
            "title": title,
            "source_url": f"{base_url}?code_insee={{codes}}",
            "key": key,
        }
        result = store(s3, entry, csv_chunks())
        if rejected and result["status"] == "uploaded":
            s3.delete_object(Bucket=BUCKET, Key=entry["key"])
            error = f"{len(rejected)} batches rejected, first: {rejected[:5]}"
            result = entry | {"status": "failed", "error": error}
        return result

    return collect_entries(collect_one, targets, workers=1, progress=progress)


def plans(grid: str) -> list[dict]:
    """PLU or PLUi in force on a GPU grid; none when the grid is unknown to the GPU."""
    try:
        docs = json.loads(fetch(f"{GPU}?grid={grid}&status=document.production")[0])
    except HTTPError as error:
        if error.status >= 500:
            raise
        return []
    return [d for d in docs if d["type"] in ("PLU", "PLUi")]


def documents() -> list[dict]:
    """PLU or PLUi in force for the département capitals and the LEM-5 sample."""
    grids = [row["CHEFLIEU"] for row in cog_rows("v_departement_2025.csv")] + list(LEM_5)
    found: dict[str, dict] = {}
    for grid in dict.fromkeys(grids):
        docs = plans(grid)
        # A commune without its own plan is usually covered by its EPCI's PLUi.
        if not docs and len(grid) == 5:
            commune, _ = fetch(f"https://geo.api.gouv.fr/communes/{grid}?fields=codeEpci")
            epci = json.loads(commune).get("codeEpci")
            docs = plans(epci) if epci else []
        found |= {doc["id"]: doc for doc in docs}
    return list(found.values())


def plu(s3: BaseClient, today: str, _only: str, progress: Progress | None = None) -> list[Entry]:
    sources: list[Source] = []
    for doc in documents():
        details = json.loads(fetch(f"{GPU}/{doc['id']}/details")[0])
        for name in details["files"]:
            lower = name.lower()
            if "reglement" in lower and not any(
                skip in lower for skip in ("graphique", "rlp", "prescription")
            ):
                sources.append(
                    {
                        "source": "plu",
                        "dataset": f"gpu-reglements/{doc['name']}",
                        "version": doc["id"],
                        "title": f"{doc['type']} {doc['grid']['title']} - {name}",
                        "url": f"{GPU}/{doc['id']}/files/{urllib.parse.quote(name)}",
                        "filename": name,
                    }
                )
    return collect_entries(lambda source: collect(s3, source, today), sources, 4, progress)


def zone_pages(partition: str) -> Iterator[bytes]:
    """One GeoJSON FeatureCollection streamed from the WFS pages of a partition."""
    yield b'{"type":"FeatureCollection","features":['
    start, first = 0, True
    while True:
        query = urllib.parse.urlencode(
            {
                "service": "WFS",
                "version": "2.0.0",
                "request": "GetFeature",
                "typeNames": "wfs_du:zone_urba",
                "outputFormat": "application/json",
                "CQL_FILTER": f"partition='{partition}'",
                "sortBy": "gid",
                "count": 1000,
                "startIndex": start,
            }
        )
        features = json.loads(fetch(f"{WFS}?{query}")[0])["features"]
        for feature in features:
            yield (b"" if first else b",") + json.dumps(feature, ensure_ascii=False).encode()
            first = False
        if len(features) < 1000:
            break
        start += 1000
    yield b"]}"


def zonage(s3: BaseClient, today: str, only: str, progress: Progress | None = None) -> list[Entry]:
    partitions = sorted({doc["name"] for doc in documents() if only in ("", doc["name"])})

    def one(partition: str) -> Entry:
        entry: Entry = {
            "source": "zonage",
            "title": f"Zonage GPU zone_urba, partition {partition}",
            "source_url": f"{WFS}?typeNames=wfs_du:zone_urba&CQL_FILTER=partition='{partition}'",
            "key": f"raw/gpu-zone-urba/{today}/{partition}.geojson.gz",
        }
        return store(s3, entry, zone_pages(partition))

    return collect_entries(one, partitions, workers=4, progress=progress)


HANDLERS: dict[str, Callable[[BaseClient, str, str, Progress | None], list[Entry]]] = {
    "dpe": dpe,
    "georisques": georisques,
    "plu": plu,
    "zonage": zonage,
}


GEORISQUES_PARTITIONS = ("sismique", "tri")
PARTITIONED = ("dpe", "georisques", "zonage")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.partition("\n")[0])
    parser.add_argument(
        "sources", nargs="+", help="source, or source:partition for dpe, georisques and zonage"
    )
    parser.add_argument("--day", help="YYYYMMDD used in the dated keys, default today (UTC)")
    args = parser.parse_args()
    wanted = [source.partition(":")[::2] for source in args.sources]
    for name, only in wanted:
        if (
            name not in HANDLERS
            or (only and name not in PARTITIONED)
            or (name == "georisques" and only and only not in GEORISQUES_PARTITIONS)
        ):
            parser.error(f"unknown source or partition: {name}:{only}".rstrip(":"))
    s3 = client()
    started = datetime.now(UTC)
    today = args.day or started.strftime("%Y%m%d")
    entries = [e for name, only in wanted for e in HANDLERS[name](s3, today, only, None)]
    if not entries:
        parser.error("nothing matched: check the partition name")
    report(s3, started, entries)


if __name__ == "__main__":
    main()
