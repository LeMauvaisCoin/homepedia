# Homepedia

Exploration immobilière territoriale en France, fondée sur des données ouvertes publiées, datées et reliées à leurs sources.

## Géographie

**Territoire**:
Une unité géographique identifiée par son code officiel (chaîne de caractères conservant les zéros initiaux) et son **Niveau territorial** dans le **Millésime géographique** courant.
_Avoid_: Zone, localité, entité géographique

**Niveau territorial**:
L'échelle géographique d'un **Territoire** : `national`, `region`, `departement`, `commune` ou `arrondissement`.
_Avoid_: Grain géographique, profondeur, maille

**Millésime géographique**:
La version du Code officiel géographique (COG) qui définit la liste des **Territoires** et leurs rattachements à une date donnée.
_Avoid_: Version de la carte, année géographique

## Données et indicateurs

**Catégorie**:
Un regroupement fonctionnel de **Thèmes** dans l'interface : Marché, Démographie, Logement, Économie, Services, Environnement et risques, Territoire.
_Avoid_: Onglet, famille de sources, domaine

**Thème**:
Un ensemble cohérent d'**Indicateurs** issus d'une même source ou chaîne de publication (par exemple Ventes immobilières DVF, Loyers d'annonce, Revenus Filosofi, Performance énergétique DPE).
_Avoid_: Enrichissement, jeu de données, table

**Indicateur**:
Une mesure nommée appartenant à un **Thème**, définie par son libellé, son unité, sa définition et sa source.
_Avoid_: Métrique, KPI, colonne

**Dimension**:
Un axe de ventilation propre à certains **Thèmes** qui découpe les **Observations** d'un même **Territoire** et d'une même année (type de logement, type de vente ou segment locatif).
_Avoid_: Filtre, segment (comme terme générique), facette

**Observation**:
Les valeurs mesurées d'un **Thème** pour un **Territoire**, une année de référence et une combinaison de **Dimensions** donnés ; une valeur absente traduit une donnée non couverte ou masquée par secret statistique et n'est jamais remplacée par zéro.
_Avoid_: Ligne, point de donnée, résultat

**Publication**:
Une version validée et datée des **Observations** d'un **Thème**, rattachée à un **Millésime géographique** et aux versions des sources collectées.
_Avoid_: Import, déploiement, mise à jour

**Seuil de publication**:
Une règle fondée sur l'effectif qui masque tout ou partie des valeurs d'une **Observation** lorsque le volume sous-jacent est trop faible (statut « faible effectif »).
_Avoid_: Limite d'affichage, filtre de qualité

## Parcours produit

**Explorateur**:
La vue combinant recherche, filtres, liste paginée et carte synchronisée pour parcourir les **Territoires** selon un **Thème** actif.
_Avoid_: Tableau de bord, recherche

**Fiche territoire**:
La page dédiée à un **Territoire** présentant la synthèse et le détail de ses **Observations** sur l'ensemble des **Thèmes** disponibles à son **Niveau territorial**.
_Avoid_: Profil, page détail, vue commune

**Comparaison**:
La mise en regard côte à côte de deux à quatre **Territoires** de même **Niveau territorial**, sur une même année et les mêmes **Dimensions** par **Thème**.
_Avoid_: Benchmark, duel

**Sélection sauvegardée**:
Un état nommé de l'**Explorateur** ou d'une **Comparaison** enregistré par un utilisateur connecté pour être rouvert ultérieurement.
_Avoid_: Favori, bookmark, preset
