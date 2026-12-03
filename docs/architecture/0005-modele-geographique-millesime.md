# ADR-0005 — Un modèle géographique millésimé

Statut : accepté (1er décembre 2026,
[LEM-17](https://linear.app/lemauvaiscoin/issue/LEM-17), décisions de
[LEM-6](../trials/lem-6-ventes-geographie.md) et
[LEM-12](../trials/lem-12-synthese.md)).

## Contexte

`territories` identifiait un territoire par son seul code. Or :

- la région `11` et le département `11` existent tous les deux ;
- les communes fusionnent et se scindent : un code change de sens d'un
  millésime du Code officiel géographique (COG) à l'autre ;
- Paris, Lyon et Marseille sont publiés tantôt à la commune, tantôt à
  l'arrondissement (le DVF est toujours à l'arrondissement) ;
- les sources arrivent sur des COG différents (CORINE, CatNat).

Chaque indicateur publié doit aussi rester relié à ses sources et pouvoir
être remplacé d'un coup par une version validée.

## Décision

```
geography_versions ──< territories >── territory_code_aliases
        │
        └──< publications >──< publication_datasets >── datasets >── sources
```

- **Clé d'un territoire** : `(geography_version, level, code)`. Pivot
  `cog-2025`. Les codes restent des `text`.
- **Cinq niveaux** : `national`, `region`, `departement`, `commune`,
  `arrondissement`. L'arrondissement municipal est un niveau à part, relié à
  sa commune par `parent_code` : un agrégat ne lit qu'un niveau, donc Paris,
  Lyon et Marseille ne sont jamais comptés deux fois.
- **`ctcd_code`** en attribut : distingue `69D` (Rhône) de `69M` (Métropole
  de Lyon).
- **Anciens codes** dans `territory_code_aliases` : un ancien code ne pointe
  que vers une commune par millésime (clé primaire), et un code encore actif
  ne peut pas être un alias (trigger). Une scission ambiguë n'est pas
  rapprochée au hasard : si l'ancien code est aujourd'hui une commune
  déléguée ou associée, le COG donne la commune qui la porte
  ([LEM-77](https://linear.app/lemauvaiscoin/issue/LEM-77)) ; sinon l'alias
  n'est pas enregistré et la ligne concernée part en rejet.
- **Millésimes** : plusieurs coexistent dans `territories`. Rien ne les
  rapproche implicitement ; l'API ne lit que le millésime courant
  (`geography_versions.is_current`, un seul à la fois).
- **Sources et jeux** : `sources` reprend les codes de `scripts/ingestion` ;
  `datasets` est une version collectée, repérée par son préfixe bronze.
- **Publications** : une par périmètre d'indicateurs (`scope`), en `draft`,
  `published` ou `withdrawn`. Un index unique n'autorise qu'une publication
  `published` par périmètre ; `publication_datasets` garde les versions de
  jeux utilisées.
- **Géométrie** : `geometry` (MultiPolygon, WGS 84) issue des contours Etalab
  à 100 m, avec un index GiST pour les deux requêtes spatiales prévues :
  emprise de la carte ([LEM-24](https://linear.app/lemauvaiscoin/issue/LEM-24))
  et recherche du territoire contenant un point.

Les tables d'indicateurs arrivent avec leurs tickets
([LEM-19](https://linear.app/lemauvaiscoin/issue/LEM-19)) et portent
`publication_id` et la clé du territoire.

## Raisons

- Une clé composée rend le mauvais rapprochement impossible plutôt que
  surveillé : une jointure qui oublie le niveau ou le millésime ne compile
  pas contre la clé étrangère.
- Publier en changeant le statut d'une publication est atomique et
  réversible : l'ancienne version reste en base, `withdrawn`.
- Les contraintes vivent dans la base parce que plusieurs jobs y écrivent
  ([ADR-0004](0004-traitements-en-jobs-databricks.md)).

## Conséquences

- Toute table d'indicateurs référence un territoire par trois colonnes.
- Un nouveau COG s'ajoute comme millésime, avec ses territoires et ses
  alias ; le basculer courant est une mise à jour de `is_current`.
- Les IRIS ne sont pas modélisés : ils viendront avec les sources à ce grain.
- Retour arrière : la migration inverse supprime les nouvelles tables et
  colonnes et rétablit la clé `code`. Elle n'est possible que tant que
  `territories` ne contient pas deux lignes de même code.
