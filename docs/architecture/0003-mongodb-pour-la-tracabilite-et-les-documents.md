# ADR-0003 — MongoDB porte la traçabilité et les documents

Statut : accepté (1er décembre 2026,
[LEM-55](https://linear.app/lemauvaiscoin/issue/LEM-55), décision d'équipe du
27 novembre dans [LEM-12](https://linear.app/lemauvaiscoin/issue/LEM-12)).

## Contexte

Le sujet impose une base relationnelle et une base non relationnelle.
PostgreSQL/PostGIS (Supabase) sert déjà les territoires et les indicateurs à
l'API ([ADR-0001](0001-supabase-reserve-a-l-api.md)). Une partie des données
du projet n'a pas de forme tabulaire stable :

- les manifestes de collecte, dont les champs varient selon la source et
  l'époque du collecteur ;
- les lignes écartées par les traitements, chacune avec la structure de sa
  source et un motif ;
- le texte des règlements d'urbanisme et ce que l'analyse textuelle en tire,
  de taille et de structure variables.

R2 suffit à stocker ces objets, mais pas à les interroger (« tous les
échecs d'une source », « la dernière version de chaque fichier »).

## Décision

MongoDB Atlas, offre Free (512 Mo), AWS Paris, base `homepedia`. Les scripts et les jobs Databricks y écrivent. Depuis
[LEM-32](https://linear.app/lemauvaiscoin/issue/LEM-32), FastAPI lit les
manifestes et rejets pour son tableau de bord administrateur avec un compte
en lecture seule. Le frontend passe par l’API.

| Collection   | Rempli par                                                                       | Document                                                                   |
| ------------ | -------------------------------------------------------------------------------- | -------------------------------------------------------------------------- |
| `manifests`  | chaque run du collecteur (`scripts/ingestion`)                                   | un fichier d'un run : source, URL, clé R2, taille, SHA-256, statut, erreur |
| `rejects`    | les jobs de traitement ([LEM-19](https://linear.app/lemauvaiscoin/issue/LEM-19)) | une ligne écartée : jeu, version, ligne d'origine, motif, run              |
| `plu_corpus` | l'analyse textuelle ([LEM-22](https://linear.app/lemauvaiscoin/issue/LEM-22))    | une page de règlement : plan, version GPU, fichier, page, texte            |

`rejects` : au-delà de quelques milliers de lignes écartées, le job y écrit un
document par run, jeu, période et motif, avec l'effectif ; les lignes
elles-mêmes restent dans le silver, avec leur motif ([pipeline.md](../pipeline.md)).

`manifests` : `_id` = `<run>/<clé R2>`, champs `run` et `run_at` ajoutés à
l'entrée du manifeste ; index `(key, run_at desc)` et `(source, status)`. Les
structures de `rejects` et `plu_corpus` sont fixées par leurs tickets.

`plu_corpus` (amendement du 2 décembre 2026) : un document par page et non par
règlement, `_id` = `<plan>/<version GPU>/<fichier>#<page>`, pour citer une page
et rester loin de la limite de 16 Mo par document. Index `(plan, file, page)`
et index plein texte en français sur `text`.

`plu_corpus` (amendement du 3 décembre 2026,
[LEM-22](https://linear.app/lemauvaiscoin/issue/LEM-22)) : les passages par
zone et thème restent dans la page, en champ `passages` (`zone`, `theme`,
`start`, `end`), découpage du texte de la page. Une collection de passages
recopierait le texte et son index plein texte, qui occupe déjà l'essentiel des
512 Mo. Le texte d'une page scannée vient de l'OCR ; `method` nomme l'outil
et la version des règles. Index `(plan, passages.zone, passages.theme)`.
L'API lit cette collection, comme elle lit déjà les manifestes.

Ce qui n'y va pas :

- les fichiers eux-mêmes (PDF, CSV, Parquet) : ils restent dans R2 ;
- les indicateurs et les territoires servis par l'API : ils restent dans
  Supabase.

## Raisons

- Chaque collection reçoit des documents de forme variable : un schéma
  relationnel imposerait une migration à chaque source ou version.
- Les données sont reconstructibles depuis R2 et les jobs : l'absence de
  sauvegarde de l'offre Free est acceptable, la limite de 512 Mo aussi tant
  que les fichiers restent dans R2.
- Atlas est joignable depuis Databricks serverless, contrairement à une base
  locale.

## Conséquences

- La chaîne de connexion vit dans le scope Databricks global `homepedia`
  (clé `mongodb-uri`) et dans le `.env` local, jamais dans le dépôt.
- Databricks serverless n'a pas d'IP fixe : la liste d'accès Atlas autorise
  `0.0.0.0/0`, et la protection repose sur le mot de passe généré de
  l'utilisateur `homepedia-jobs`.
- Les manifestes JSON dans R2 restent la référence ; MongoDB en est l'index.
  `scripts/ingestion/sync_manifests.py` le reconstruit à tout moment.
- Retour arrière : supprimer la base `homepedia` d'Atlas ne perd aucune donnée
  source.
