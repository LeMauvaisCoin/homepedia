# Contrat de l'API et client TypeScript

Les schémas de l'API n'existent qu'à un endroit : les modèles Pydantic et les
routes FastAPI de `apps/api`. Tout le reste en est dérivé.

```
apps/api (Pydantic, FastAPI)
  └─ bun run generate
       ├─ apps/api/openapi.json               contrat OpenAPI, versionné
       └─ packages/api-client/src/generated   types, SDK fetch, options TanStack Query
            └─ apps/web                        import { listTerritoriesOptions } from "@homepedia/api-client/react-query"
```

`openapi.json` servira aussi la référence Mintlify et le MCP.

## Modifier l'API

1. Changer les modèles ou les routes dans `apps/api`.
2. `bun run generate`, puis committer `openapi.json` et le client régénéré
   avec le changement.
3. La CI relance la génération (`bun run generate:check`) et refuse toute
   différence avec la copie versionnée. Le client ne se corrige jamais à la
   main ; il est exclu du lint et du formatage, mais compilé par le typecheck
   du frontend.

## Règles du contrat

- `operation_id` explicite et stable sur chaque route (`listTerritories`) : il
  nomme les fonctions du client et les pages de documentation.
- Descriptions et exemples dans le code Python (`Field(description=…,
examples=…)`), pas dans un fichier à part.
- Résumés, descriptions et messages d'erreur en anglais, comme le reste du
  code.
- Listes paginées : `PaginationDep` (`homepedia_api.pagination`) porte
  `limit`/`offset` bornés de la route jusqu'au repository ; réponse
  `{ items, total, limit, offset }`.
- Erreurs au format `application/problem+json` (RFC 9457) via
  `homepedia_api.errors.Problem`, déclarées dans `responses` pour apparaître
  dans le contrat.
- Les pannes suivent le même format : 503 quand la base est injoignable
  (`responses={503: PROBLEM_RESPONSE}` sur chaque route qui l'interroge), 500
  pour toute exception inattendue, déclaré une fois pour toute l'application.
  Le détail de l'exception va dans les logs, jamais dans la réponse.
- L'export OpenAPI fonctionne hors ligne : `create_app()` ne lit ni
  configuration ni base de données. `bun run generate` régénère aussi
  `tables.py` et demande donc la base locale
  ([ADR-0002](architecture/0002-requetes-sqlalchemy-core.md)).

## TypeScript 7 et le générateur

Le dépôt compile avec TypeScript 7, qui n'expose plus l'API JavaScript du
compilateur. `@hey-api/openapi-ts` en a besoin : `packages/api-client` épingle
donc `typescript@6.0.2` pour le seul générateur. Ne pas le remplacer par un
alias `npm:@typescript/typescript6` : Bun 1.4.0 échoue à résoudre le lockfile
avec cet alias.

## Exploration publique

| Opération                                    | Paramètres                                                                                                                | Résultat                                                                                                                                  |
| -------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| `GET /v1/catalogue`                          | Aucun                                                                                                                     | Indicateurs, unités, définitions, sources, méthode, limites, publication de ventes courante et résumé de l'ensemble des 29 thèmes publiés |
| `GET /v1/themes`                             | `category` (facultatif)                                                                                                   | Liste des 29 thèmes d'indicateurs, leurs catégories, niveaux publiés, dimensions, définitions, sources, méthodes, limites et publications |
| `GET /v1/themes/{theme}/indicators`          | `level`, `code`, `codes` (répétable), `year`, `dwelling_type`, `sale_type`, `segment`, `sort`, `order`, `limit`, `offset` | Observations paginées du thème demandé, avec dimensions, valeurs (`null` conservé), définitions et provenance de la publication active    |
| `GET /v1/themes/{theme}/comparison`          | `level`, deux à quatre `codes` distincts (répétable), `year`, `dwelling_type`, `sale_type`, `segment`                     | Observations des territoires du même niveau dans l’ordre demandé, pour les mêmes critères                                                 |
| `GET /v1/territories`                        | `q`, `level`, `codes` (répétable), `department_code`, `region_code`, `sort`, `order`, `limit`, `offset`                   | Territoires et centroïdes WGS 84 du millésime géographique courant                                                                        |
| `GET /v1/territories/{level}/{code}/profile` | `themes` (répétable, facultatif), `year` (facultatif)                                                                     | Fiche territoire multi-thèmes agrégeant les dernières observations publiées (ou l'année demandée) par thème                               |
| `GET /v1/indicators`                         | `level`, `code`, `codes` (paramètre répétable), `year`, `dwelling_type`, `sale_type`, `sort`, `order`, `limit`, `offset`  | Observations de ventes DVF paginées, effectifs, définitions et références de la publication (rétrocompatible)                             |
| `GET /v1/comparison`                         | Deux à quatre `codes` de commune distincts (paramètre répétable), `year`, `dwelling_type`, `sale_type`                    | Observations de ventes DVF des communes dans l’ordre demandé, pour les mêmes critères (rétrocompatible)                                   |

La recherche territoriale ignore la casse. Elle cherche une partie du nom,
un préfixe du code ou l’ancien code exact d’une commune. Le tri est croissant
par nom par défaut. Les autres clés autorisées sont `code` et `population`.
Les observations sont triées par année décroissante par défaut. Les autres
clés autorisées sont `code`, `sales_count` et `median_price_m2`. Dans les
deux listes, `order` accepte `asc` ou `desc`, et les valeurs nulles sont
placées en fin de résultat. Les filtres s’appliquent avant le tri et la
pagination. Le total correspond à toute la sélection filtrée.

Sur `/v1/territories` et `/v1/themes/{theme}/indicators`, `limit` accepte de
1 à 120 lignes (20 par défaut). Une page suffit pour les 101 départements
avec une année et une combinaison de dimensions. Le filtre `codes` accepte
jusqu’à 120 codes exacts. Préciser `level` pour éviter de confondre deux
territoires portant le même code. La route `/v1/indicators` conserve sa
limite de 100 lignes et 100 codes.

La comparaison thématique accepte un niveau commun parmi `commune` (par
défaut), `arrondissement`, `departement` et `region`. La requête
`/v1/themes/income/comparison?level=departement&codes=01&codes=69`
compare l’Ain et le Rhône pour la dernière année publiée du thème.
Un niveau que le thème ne couvre pas entraîne une erreur 422. Un code
inconnu au niveau choisi entraîne une erreur 404.

Exemple de comparaison : `/v1/comparison?codes=01053&codes=69123&year=2025`.
Par défaut, elle compare les ventes (`Vente`) d’appartements (`Appartement`)
pour la dernière année publiée. `VEFA` et `Maison` permettent de changer
la sélection. Une commune inconnue renvoie une erreur 404. Chaque ligne a
une observation `available`, `low_count` si les quartiles sont masqués
(moins de 15 ventes), ou `missing` en l’absence d’observation pour les
critères communs. Les médianes sont masquées sous 5 ventes. On ne remplace
jamais les valeurs absentes par zéro ni par une valeur d’une autre année.

Le jeu local fournit des communes mais aucune publication de ventes.
Les listes d’observations sont alors vides, et l’information de
publication vaut `null`. Les sources, la méthode et les définitions
restent accessibles. Voir [le pipeline DVF](pipeline.md#ventes-dvf)
pour la couverture et les règles de publication.

Les routes `/v1/themes/{theme}/indicators` et `/v1/themes/{theme}/comparison`
couvrent l'ensemble des 29 thèmes publiés en base (`sales`, `rents`, `income`,
`population`, `employment`, `housing`, `energy`, `vacancy`, `condominiums`,
`construction`, `social_housing`, `businesses`, `business_creations`,
`facilities`, `primary_schools`, `middle_schools`, `high_schools`,
`medical_access`, `fibre`, `crime`, `risks`, `clay_risk`, `seismic_tri`,
`radon`, `water`, `coastline`, `consumption`, `land_cover`, `addresses`).
Dans `/v1/catalogue`, la liste `themes` référence chaque thème par
`indicator_codes` (les définitions complètes restent dans `indicators` sans
duplication) ; `/v1/themes` renvoie les définitions regroupées par thème.
Le paramètre `sort` accepte `year`, `code` ou n'importe quel code d'indicateur
du thème demandé ; les filtres de dimension (`dwelling_type`, `sale_type`,
`segment`) ne sont acceptés que par les thèmes qui les publient (erreur 422
sinon). En comparaison (`/v1/themes/{theme}/comparison`), `status` vaut
`low_count` lorsque le seuil d'effectif masque les statistiques de synthèse
(moins de 15 ventes sur `sales`, moins de 5 diagnostics DPE sur `energy`),
`missing` en l'absence de ligne pour le territoire et l'année partagée, et
`available` dès qu'une ligne publiée existe (y compris si toutes ses valeurs
sont `null` par secret statistique : `null` n'est jamais remplacé par `0`).
Sur `/v1/territories/{level}/{code}/profile`, chaque thème indique son statut
(`available`, `missing` ou `unpublished`) et renvoie, sans filtre `year`, la dernière
observation de chaque combinaison de dimensions. Les appartements et les maisons
peuvent donc avoir des années différentes. Le champ `year` du thème donne l’année
la plus récente du groupe. Pour chaque valeur, lire l’année de l’observation.
Une année demandée explicitement exclut toutes les autres.

La géométrie des listes se limite à deux coordonnées par territoire.
Le contrat n’impose aucun objectif de durée mesuré sur l’échantillon local.
Les mesures de volume et de durée sur des données représentatives sont
suivies dans [LEM-38](https://linear.app/lemauvaiscoin/issue/LEM-38).

## Urbanisme

Les règlements écrits des PLU, publiés par
[LEM-22](https://linear.app/lemauvaiscoin/issue/LEM-22) dans MongoDB
([pipeline.md](pipeline.md#règlements-plu-texte)).

| Opération                         | Paramètres                                                                                                 | Résultat                                                                                                         |
| --------------------------------- | ---------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| `GET /v1/urban-planning/zones`    | `commune` (obligatoire), `zone_type`, `label`, `include_geometry`, `simplify_tolerance`, `limit`, `offset` | Polygones du zonage PLU/PLUi issus de PostGIS (surface en ha, GeoJSON simplifié en option) et synthèse des zones |
| `GET /v1/urban-planning/passages` | `commune` (obligatoire), `zone`, `theme`, `q`, `limit`, `offset`                                           | Passages cités : plan, version, fichier, page, zone, thème, texte, origine du texte, lien vers la page du PDF    |
| `GET /v1/urban-planning/coverage` | `commune` (facultatif)                                                                                     | Communes, plans, règlements, annexes, pages, pages scannées, pages lues par OCR, pages découpées                 |

Une commune reçoit les passages des plans qui la zonent dans le zonage publié.
Sans règlement publié, la page est vide. Seul le règlement écrit du PLU est
servi : les annexes (plans de prévention des risques, publicité, eau…) sont
comptées dans `annexes` et laissées hors des autres compteurs. `zone` est un
libellé du zonage du plan ou la zone de ses secteurs (`UA` pour `UA1`),
comparé exactement ; `general` regroupe les dispositions communes et les
passages dont la zone n'a pas pu être lue.
`q` sélectionne les pages par recherche plein texte en français, les plus
pertinentes d'abord, puis leurs passages qui respectent les autres filtres.
Sans `q`, l'ordre est plan, fichier, page, position dans la page.

Le thème vient de règles par mots-clés (précision 83 %, rappel 81 % sur
l'échantillon `test`) : il aide à chercher, pas à décider. Un passage
`text_source: "ocr"` vient d'une page scannée : relire la page du PDF avant de
le citer. Sans `MONGODB_URI`, `/passages` et `/coverage` renvoient 503.
`GET /v1/urban-planning/zones` interroge uniquement PostgreSQL/PostGIS (`urban_zones`)
et fonctionne sans MongoDB ; `include_geometry=false` par défaut renvoie les métadonnées
et la synthèse complète (`summary`) par libellé et type de zone (`U`, `AUc`, `AUs`,
`A`, `Ah`, `N`, `Nh`), tandis que `include_geometry=true` ajoute les polygones GeoJSON
simplifiés en WGS 84 (`simplify_tolerance`, `0` pour la géométrie complète). Pour
borner la taille des réponses, `include_geometry=true` limite `limit` à 25 zones par
page (et à 10 zones lorsque `simplify_tolerance=0`).

## Sélections enregistrées

Les routes privées `/v1/saved-selections` enregistrent les paramètres de
l’explorateur. Les champs `level`, `theme` et `segment` valent respectivement
`commune`, `sales` et `flat` par défaut. Les codes `selected` et `compare`
doivent respecter le format du niveau choisi. La valeur `metric` de `sort`
rétablit le tri par indicateur dans l’interface. Les données sont relues à
partir des publications actives à l’ouverture de la sélection.

## Exports CSV

Les deux téléchargements portent sur les ventes DVF des communes et
nécessitent un jeton de session Clerk. En mode comparaison, l’explorateur
transmet les codes dans l’ordre choisi.

| Opération                     | Contenu du fichier                                                                                                             |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| `GET /v1/exports/territories` | Toutes les communes qui correspondent à la recherche et aux filtres géographiques, y compris celles sans observation de vente. |
| `GET /v1/exports/comparison`  | Une ligne par commune parmi les deux à quatre codes sélectionnés, avec les mêmes valeurs que la comparaison publique.          |

Le fichier utilise UTF-8, la virgule comme séparateur et le point pour les
décimales. Dans un tableur, importer `code_insee` et les codes administratifs
en texte pour conserver les zéros initiaux. Une cellule vide indique une
valeur absente ou sous le seuil de publication. Les en-têtes donnent les
unités. Chaque ligne conserve l’année, le type de logement, le type de vente,
le millésime géographique, les filtres JSON et les informations de méthode.
Lorsqu’une publication existe, la ligne contient aussi sa date, son
identifiant et les versions des jeux sources.

Avec le jeu local, une recherche sur `01053` renvoie une ligne pour
Bourg-en-Bresse. Ses colonnes de prix sont vides en l’absence de publication.
Un résultat vide contient uniquement les en-têtes. Au-delà de 5 000 communes,
l’API renvoie HTTP 413 et invite à préciser les filtres. Un délai de dix
secondes interrompt la lecture synchrone. Voir les [mesures locales](validation.md).
