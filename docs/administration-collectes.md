# Administration des collectes

Ouvrir `/admin/collecte` avec une session Clerk administrateur
([LEM-32](https://linear.app/lemauvaiscoin/issue/LEM-32)). L’API vérifie ce
rôle sur chaque requête, y compris à l’ouverture du flux SSE. Le tableau
indique la disponibilité du service, les collectes récentes, le nombre de
fichiers traités quand il est connu et la dernière publication active de
chaque périmètre.

La liste des manifestes utilise l’index MongoDB de `homepedia.manifests`.
Le manifeste de référence reste dans R2 à
`raw/_manifests/<identifiant de collecte>.json`. Si l’indexation MongoDB
échoue, la collecte garde son manifeste R2. Le script
`scripts/ingestion/sync_manifests.py` permet de reconstruire l’index.
Les rejets viennent de `homepedia.rejects` et représentent les lignes écartées
par les règles de traitement, avec leur motif. Les échecs de collecte
apparaissent dans le manifeste et dans l’historique de la file.

## Trier et filtrer les tableaux

Cliquer sur un en-tête pour trier les lignes par ordre croissant, puis
décroissant. Un troisième clic rétablit l’ordre initial. Le bouton
**Réinitialiser** efface aussi le filtre du tableau.

La recherche porte sur la source ou le numéro dans l’historique, sur le titre
ou la clé du fichier dans les manifestes et sur le jeu de données dans les
rejets. L’API applique la recherche et le tri avant la pagination. Chaque
modification ramène à la première page du tableau concerné.

La première page de l’historique sans filtre ni tri personnalisé suit le flux
en direct. Pour les autres vues de l’historique, l’application interroge
l’API toutes les dix secondes.

## Démarrer le service

Appliquer les migrations PostgreSQL dans l’environnement de développement,
puis lancer le service à la racine du dépôt. Utiliser une base de
développement et des identifiants de collecte propres à cet environnement.

```sh
uv sync --locked
uv run --env-file apps/api/.env --env-file .env python -m homepedia_api.collection_worker
```

Le premier fichier fournit `DATABASE_URL`. Le second fournit
`R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` et `MONGODB_URI`, comme pour les
collecteurs [bronze](bronze.md). Configurer également `MONGODB_URI` côté API
pour lire les collections existantes, avec des droits en lecture seule.
L’exploration publique fonctionne sans MongoDB. Sans configuration ou en
cas de panne MongoDB, les listes de manifestes et de rejets sont
indisponibles, tandis que le suivi de la file et des publications reste
accessible.

Pour exécuter le service de collecte dans un processus dédié, utiliser la
racine du dépôt comme répertoire de travail et cette commande de démarrage :

```sh
uv run --locked python -m homepedia_api.collection_worker
```

Avec l’image de l’API, donner au worker sa propre commande de démarrage, `/app/.venv/bin/python -m homepedia_api.collection_worker`. Cette image inclut le catalogue et les scripts bronze. Le service HTTP conserve sa commande de démarrage par défaut.

Fournir les quatre variables via l’environnement du service. L’API et le
service de collecte partagent le schéma PostgreSQL privé `collection_queue`.
Utiliser la connexion directe ou le pooler en mode session. Le mode
transaction perd les verrous de session et les notifications PostgreSQL
utilisés par le service.

## Lancer ou relancer une collecte

Choisir une source du catalogue et sélectionner **Lancer la collecte**.
Une demande peut rester en attente pendant une indisponibilité du service.
Le worker effectue une collecte à la fois avec les collecteurs existants.
Il devient indisponible après 90 secondes sans signal.

**Relancer** crée une nouvelle tentative liée à la précédente. Le jour UTC
d’origine est conservé pour reprendre les fichiers qui utilisent une clé
datée. Pour une source qui indique sa propre version, le collecteur conserve
les règles de versionnement de cette source. Les objets déjà présents sont
traités selon les règles de reprise existantes. PostgreSQL conserve
l’identifiant Clerk de la personne qui a fait la demande, l’heure, la
tentative précédente et le résultat. Une source ne peut avoir qu’une
tentative active et une tentative échouée ne peut être relancée qu’une fois
directement. Une nouvelle tentative échouée peut à son tour être relancée.

Si le worker s’arrête brutalement, la tentative apparaît comme interrompue
après expiration de son signal. Le worker de remplacement vérifie la file
au démarrage puis toutes les dix secondes. Quand le signal a expiré et
que la session PostgreSQL du collecteur a rendu son verrou, la tentative
est marquée en échec et la file reprend avec la demande suivante. Les
fichiers déjà comptés restent visibles dans l’historique. Une nouvelle
tentative pour la même source reste une action manuelle. Tant que le
collecteur tient son verrou, sa tentative conserve la place dans la file
et une relance est refusée. Les états de la file ne modifient pas la
publication active.

## Vérifier localement

Avec une base de test migrée, `bun run test:integration` vérifie la
progression, l’échec, les relances concurrentes, la reprise après
interruption et la fin du flux SSE à l’expiration de la session. Ces tests
utilisent les vrais états Procrastinate et remplacent la collecte externe.
