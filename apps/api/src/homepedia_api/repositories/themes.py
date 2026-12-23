from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import (
    Column,
    RowMapping,
    Select,
    Table,
    Text,
    cast,
    func,
    literal,
    select,
    tuple_,
    union_all,
)
from sqlalchemy.ext.asyncio import AsyncConnection

from homepedia_api.public_models import TerritoryLevel
from homepedia_api.repositories.pagination import read_page
from homepedia_api.repositories.territories import CURRENT_VINTAGE
from homepedia_api.tables import (
    t_addresses_indicators,
    t_business_creations_indicators,
    t_businesses_indicators,
    t_clay_risk_indicators,
    t_coastline_indicators,
    t_condominiums_indicators,
    t_construction_indicators,
    t_consumption_indicators,
    t_crime_indicators,
    t_datasets,
    t_employment_indicators,
    t_energy_indicators,
    t_facilities_indicators,
    t_fibre_indicators,
    t_high_schools_indicators,
    t_housing_indicators,
    t_income_indicators,
    t_indicators,
    t_land_cover_indicators,
    t_medical_access_indicators,
    t_middle_schools_indicators,
    t_population_indicators,
    t_primary_schools_indicators,
    t_publication_datasets,
    t_publications,
    t_radon_indicators,
    t_rents_indicators,
    t_risks_indicators,
    t_sales_indicators,
    t_seismic_tri_indicators,
    t_social_housing_indicators,
    t_sources,
    t_vacancy_indicators,
    t_water_indicators,
)
from homepedia_api.theme_models import ThemeCategory, ThemeCode, ThemeIndicatorFilters

_BASE_COLUMNS = frozenset({"publication_id", "geography_version", "level", "code", "year"})

_ALL_LEVELS: tuple[TerritoryLevel, ...] = (
    "national",
    "region",
    "departement",
    "commune",
    "arrondissement",
)
_NO_ARRONDISSEMENT: tuple[TerritoryLevel, ...] = ("national", "region", "departement", "commune")
_NO_NATIONAL: tuple[TerritoryLevel, ...] = ("region", "departement", "commune", "arrondissement")
_LOCAL_LEVELS: tuple[TerritoryLevel, ...] = ("commune", "arrondissement")
_COMMUNE_ONLY: tuple[TerritoryLevel, ...] = ("commune",)

SALES_METHOD = (
    "DVF géolocalisée. Les ventes retenues sont regroupées par année, territoire, type de "
    "logement et type de vente. Le prix au m² divise le prix (dépendances comprises) par "
    "la surface bâtie du logement. Chaque niveau est calculé directement à partir des ventes."
)
SALES_LIMITS = (
    "La DVF ne couvre pas la Moselle, le Bas-Rhin, le Haut-Rhin ni Mayotte. "
    "La première et la dernière année de la source peuvent être incomplètes. "
    "Les médianes sont publiées à partir de 5 ventes et les quartiles à partir de 15. "
    "Une valeur absente ne correspond pas à zéro."
)


@dataclass(frozen=True, slots=True)
class ThemeSpec:
    """Declarative binding between a public theme code and its SQLAlchemy indicator table."""

    code: ThemeCode
    table: Table
    label: str
    category: ThemeCategory
    levels: tuple[TerritoryLevel, ...]
    dimensions: tuple[str, ...]
    default_dimensions: Mapping[str, str]
    method: str
    limits: str

    @property
    def value_columns(self) -> tuple[str, ...]:
        excluded = _BASE_COLUMNS | set(self.dimensions)
        return tuple(col.name for col in self.table.columns if col.name not in excluded)

    @property
    def selectable_columns(self) -> tuple[Column[Any], ...]:
        names = ("code", "level", "year", *self.dimensions, *self.value_columns)
        return tuple(self.table.c[name] for name in names)

    @property
    def sort_columns(self) -> dict[str, Column[Any]]:
        columns: dict[str, Column[Any]] = {
            "year": self.table.c.year,
            "code": self.table.c.code,
        }
        for name in self.value_columns:
            columns[name] = self.table.c[name]
        return columns


THEME_SPECS: tuple[ThemeSpec, ...] = (
    ThemeSpec(
        code="sales",
        table=t_sales_indicators,
        label="Ventes immobilières (DVF)",
        category="market",
        levels=_ALL_LEVELS,
        dimensions=("dwelling_type", "sale_type"),
        default_dimensions={"dwelling_type": "Appartement", "sale_type": "Vente"},
        method=SALES_METHOD,
        limits=SALES_LIMITS,
    ),
    ThemeSpec(
        code="rents",
        table=t_rents_indicators,
        label="Loyers d'annonce (Carte des loyers)",
        category="market",
        levels=_LOCAL_LEVELS,
        dimensions=("segment",),
        default_dimensions={"segment": "flat"},
        method=(
            "Carte des loyers (ANIL / ministère chargé du logement). Loyer d'annonce mensuel au "
            "m², charges comprises, prédit par modèle par segment (appartement, 1-2 pièces, "
            "3 pièces et plus, maison) avec intervalle de prédiction et maille d'estimation."
        ),
        limits=(
            "Il s'agit d'un loyer d'annonce prédit et non d'un loyer signé. Aucune agrégation "
            "au-dessus de la commune. Toujours afficher estimated_on : la majorité des communes "
            "sont estimées sur une maille de communes voisines."
        ),
    ),
    ThemeSpec(
        code="income",
        table=t_income_indicators,
        label="Revenus et pauvreté (Filosofi)",
        category="demographics",
        levels=_NO_NATIONAL,
        dimensions=(),
        default_dimensions={},
        method=(
            "INSEE Filosofi (Melodi). Niveau de vie médian annuel (€/an) et taux de pauvreté à "
            "60 % (%) lus tels quels pour chaque niveau publié par l'INSEE."
        ),
        limits=(
            "Filosofi ne couvre pas la Guadeloupe, la Martinique, la Guyane ni Mayotte et ne "
            "publie pas de niveau national. Une valeur vide traduit le secret statistique ; "
            "l'absence de ligne indique un territoire non couvert."
        ),
    ),
    ThemeSpec(
        code="population",
        table=t_population_indicators,
        label="Population et âges (Recensement)",
        category="demographics",
        levels=_ALL_LEVELS,
        dimensions=(),
        default_dimensions={},
        method=(
            "Recensement de la population (INSEE Melodi). Population totale et répartition en "
            "sept tranches d'âge sans recouvrement, publiées directement par l'INSEE à chaque "
            "niveau."
        ),
        limits=(
            "Les effectifs du recensement sont des estimations pondérées non entières. "
            "Mayotte n'est pas couverte par ces fichiers."
        ),
    ),
    ThemeSpec(
        code="employment",
        table=t_employment_indicators,
        label="Emploi et activité (Recensement)",
        category="demographics",
        levels=_ALL_LEVELS,
        dimensions=(),
        default_dimensions={},
        method=(
            "Recensement de la population (INSEE Melodi). Population des 15 à 64 ans, actifs, "
            "actifs occupés et chômeurs, tous sexes et tous diplômes confondus."
        ),
        limits=(
            "Les effectifs sont des estimations pondérées non entières. Les taux d'activité et "
            "de chômage se calculent à la lecture. Mayotte n'est pas couverte."
        ),
    ),
    ThemeSpec(
        code="housing",
        table=t_housing_indicators,
        label="Parc de logements (Recensement)",
        category="housing",
        levels=_ALL_LEVELS,
        dimensions=(),
        default_dimensions={},
        method=(
            "Recensement de la population (INSEE Melodi). Logements par catégorie d'occupation "
            "(résidences principales, secondaires, vacants), type (maisons, appartements) et "
            "statut d'occupation (propriétaires, locataires, parc social)."
        ),
        limits=(
            "Les effectifs sont des estimations pondérées non entières. Les parts se calculent "
            "à la lecture. Mayotte n'est pas couverte."
        ),
    ),
    ThemeSpec(
        code="energy",
        table=t_energy_indicators,
        label="Performance énergétique (DPE)",
        category="housing",
        levels=_ALL_LEVELS,
        dimensions=("dwelling_type",),
        default_dimensions={"dwelling_type": "Appartement"},
        method=(
            "DPE des logements existants (ADEME), cumulés depuis juillet 2021 par territoire et "
            "type de logement (Maison, Appartement) : nombre de diagnostics, répartition par "
            "étiquette A à G et consommation médiane d'énergie primaire (kWh/m²/an)."
        ),
        limits=(
            "Décrit le parc diagnostiqué (vente ou location), pas l'ensemble du parc. "
            "La médiane est publiée à partir de 5 diagnostics. Un logement diagnostiqué plusieurs "
            "fois sans déclaration de remplacement est compté plusieurs fois."
        ),
    ),
    ThemeSpec(
        code="vacancy",
        table=t_vacancy_indicators,
        label="Logements vacants (LOVAC)",
        category="housing",
        levels=_LOCAL_LEVELS,
        dimensions=(),
        default_dimensions={},
        method=(
            "Base LOVAC (Cerema). Logements du parc privé, logements vacants et logements "
            "vacants depuis plus de deux ans au 1er janvier de l'année précédente. Paris, Lyon "
            "et Marseille sont sommés depuis leurs arrondissements."
        ),
        limits=(
            "Le secret statistique masque de nombreuses valeurs : aucune agrégation au-dessus "
            "de la commune. Le millésime 2026 ne publie pas le parc privé. La source fiscale "
            "change en 2025, créant une rupture de série."
        ),
    ),
    ThemeSpec(
        code="condominiums",
        table=t_condominiums_indicators,
        label="Copropriétés (RNIC)",
        category="housing",
        levels=_ALL_LEVELS,
        dimensions=(),
        default_dimensions={},
        method=(
            "Registre national d'immatriculation des copropriétés (RNIC). Copropriétés "
            "immatriculées, lots d'habitation, copropriétés de 50 logements et plus, construites "
            "avant 1949 et sans mandat de syndic en cours, comptés à tous les niveaux."
        ),
        limits=(
            "L'immatriculation est déclarative : les copropriétés non immatriculées manquent. "
            "La période de construction manque dans près d'un quart des lignes et l'absence de "
            "mandat décrit ce qui est déclaré au registre."
        ),
    ),
    ThemeSpec(
        code="construction",
        table=t_construction_indicators,
        label="Permis de construire (Sitadel)",
        category="housing",
        levels=_NO_ARRONDISSEMENT,
        dimensions=(),
        default_dimensions={},
        method=(
            "Base Sitadel des autorisations d'urbanisme créant des logements, hors autorisations "
            "annulées. Autorisations, logements autorisés (individuels et collectifs) et "
            "logements dont le chantier est déclaré commencé ou terminé."
        ),
        limits=(
            "Une autorisation ne garantit pas la construction. Les ouvertures de chantier sont "
            "déclaratives : started_dwellings est un minimum sur les années récentes. Sitadel "
            "ne publie pas le niveau arrondissement."
        ),
    ),
    ThemeSpec(
        code="social_housing",
        table=t_social_housing_indicators,
        label="Logements sociaux (RPLS)",
        category="housing",
        levels=_ALL_LEVELS,
        dimensions=(),
        default_dimensions={},
        method=(
            "Répertoire des logements locatifs des bailleurs sociaux (RPLS). Logements sociaux, "
            "maisons individuelles, logements en quartier prioritaire, construits depuis 2015, "
            "dotés d'une étiquette énergie et classés E, F ou G."
        ),
        limits=(
            "Répertoire exhaustif : 0 indique l'absence de logement social. L'étiquette énergie "
            "manque pour une partie du parc (notamment à La Réunion) : rapporter "
            "energy_label_e_f_g à with_energy_label."
        ),
    ),
    ThemeSpec(
        code="businesses",
        table=t_businesses_indicators,
        label="Entreprises et établissements (INSEE)",
        category="economy",
        levels=_ALL_LEVELS,
        dimensions=(),
        default_dimensions={},
        method=(
            "Stocks d'entreprises et d'établissements (INSEE Melodi). Unités légales, "
            "établissements et répartition des établissements en neuf grands secteurs d'activité."
        ),
        limits=(
            "Les petites communes regroupées par l'INSEE pour secret statistique ainsi que la "
            "commune porteuse ont des valeurs vides. Un nombre d'établissements ne localise pas "
            "un commerce précis."
        ),
    ),
    ThemeSpec(
        code="business_creations",
        table=t_business_creations_indicators,
        label="Créations d'entreprises (INSEE)",
        category="economy",
        levels=_ALL_LEVELS,
        dimensions=(),
        default_dimensions={},
        method=(
            "Créations d'entreprises et d'établissements (INSEE Melodi), toutes activités "
            "confondues : créations d'entreprises, d'entreprises individuelles et "
            "d'établissements."
        ),
        limits="Une valeur vide correspond au secret statistique ; 0 est un vrai zéro.",
    ),
    ThemeSpec(
        code="facilities",
        table=t_facilities_indicators,
        label="Équipements et services (BPE)",
        category="services",
        levels=_ALL_LEVELS,
        dimensions=(),
        default_dimensions={},
        method=(
            "Base permanente des équipements (INSEE Melodi). Nombre total d'équipements et "
            "totaux des sept domaines (services, commerces, enseignement, santé, transports, "
            "sports-loisirs-culture, tourisme)."
        ),
        limits=(
            "Chaque territoire du COG reçoit une ligne : 0 est un vrai zéro indiquant l'absence "
            "d'équipement recensé dans le domaine."
        ),
    ),
    ThemeSpec(
        code="primary_schools",
        table=t_primary_schools_indicators,
        label="Écoles primaires (IPS)",
        category="services",
        levels=_LOCAL_LEVELS,
        dimensions=(),
        default_dimensions={},
        method=(
            "Éducation nationale. Par commune ou arrondissement et par rentrée : nombre d'écoles "
            "publiques et privées sous contrat, nombre avec IPS, et IPS moyen, minimal et "
            "maximal."
        ),
        limits=(
            "La moyenne n'est pas pondérée par les effectifs. Une commune sans ligne n'a aucune "
            "école dans le fichier (hors établissements hors contrat). Aucune agrégation "
            "au-dessus de la commune."
        ),
    ),
    ThemeSpec(
        code="middle_schools",
        table=t_middle_schools_indicators,
        label="Collèges (IPS)",
        category="services",
        levels=_LOCAL_LEVELS,
        dimensions=(),
        default_dimensions={},
        method=(
            "Éducation nationale. Par commune ou arrondissement et par rentrée : nombre de "
            "collèges publics et privés sous contrat, nombre avec IPS, et IPS moyen, minimal "
            "et maximal."
        ),
        limits=(
            "La moyenne n'est pas pondérée par les effectifs. Une commune sans ligne n'a aucun "
            "collège dans le fichier. Aucune agrégation au-dessus de la commune."
        ),
    ),
    ThemeSpec(
        code="high_schools",
        table=t_high_schools_indicators,
        label="Lycées (résultats et valeur ajoutée)",
        category="services",
        levels=_LOCAL_LEVELS,
        dimensions=(),
        default_dimensions={},
        method=(
            "Indicateurs de résultat des lycées généraux et technologiques (Éducation "
            "nationale). Nombre de lycées, lycées publics, candidats présents, taux de réussite "
            "et valeur ajoutée pondérés par les candidats."
        ),
        limits=(
            "Seules les communes dotées d'un lycée ont une ligne. Pour la valeur ajoutée, 0 "
            "signifie conforme à l'attendu tandis qu'une valeur vide signifie non publiée. "
            "Aucune agrégation au-dessus de la commune."
        ),
    ),
    ThemeSpec(
        code="medical_access",
        table=t_medical_access_indicators,
        label="Accès aux médecins généralistes (APL)",
        category="services",
        levels=_NO_NATIONAL,
        dimensions=(),
        default_dimensions={},
        method=(
            "Accessibilité potentielle localisée aux médecins généralistes (DREES), en "
            "consultations accessibles par an et par habitant, tous âges et médecins de moins "
            "de 65 ans. Les niveaux supérieurs sont pondérés par la population standardisée."
        ),
        limits=(
            "0 est un vrai zéro. Mayotte est absente du fichier (aucune ligne nationale). "
            "Quelques communes rétablies récemment restent agrégées avec leur ancienne commune "
            "fusionnée."
        ),
    ),
    ThemeSpec(
        code="fibre",
        table=t_fibre_indicators,
        label="Couverture fibre optique (Arcep)",
        category="services",
        levels=_ALL_LEVELS,
        dimensions=(),
        default_dimensions={},
        method=(
            "Déploiements FttH (Arcep). Nombre estimé de locaux et nombre de locaux "
            "raccordables à la fibre optique, sommés depuis les communes à tous les niveaux."
        ),
        limits=(
            "Le taux de couverture se calcule à la lecture. Le nombre de locaux est une "
            "estimation de l'Arcep pouvant différer légèrement du recensement."
        ),
    ),
    ThemeSpec(
        code="crime",
        table=t_crime_indicators,
        label="Délinquance enregistrée (Ministère de l'Intérieur)",
        category="services",
        levels=_LOCAL_LEVELS,
        dimensions=(),
        default_dimensions={},
        method=(
            "Base communale de la délinquance enregistrée (SSMSI). Quinze indicateurs de faits "
            "enregistrés par la police et la gendarmerie, accompagnés de la population et du "
            "nombre de logements de référence."
        ),
        limits=(
            "Ce sont des faits enregistrés, pas la délinquance subie. Les faibles effectifs ne "
            "sont pas diffusés (valeur vide) ; 0 est un vrai zéro. Rapporter les cambriolages "
            "aux logements et les autres faits à la population. Aucune agrégation au-dessus "
            "de la commune."
        ),
    ),
    ThemeSpec(
        code="risks",
        table=t_risks_indicators,
        label="Risques naturels et technologiques (GASPAR)",
        category="environment_risks",
        levels=_COMMUNE_ONLY,
        dimensions=(),
        default_dimensions={},
        method=(
            "Base GASPAR (Géorisques) : arrêtés de catastrophe naturelle depuis 1982, plans de "
            "prévention des risques naturels opposables, présence en atlas des zones inondables "
            "et sept risques majeurs du DDRM."
        ),
        limits=(
            "Indicateurs communaux : ils ne mesurent pas l'exposition d'une parcelle précise. "
            "Seuls les plans opposables sont comptés. 0 ou false est un vrai zéro."
        ),
    ),
    ThemeSpec(
        code="clay_risk",
        table=t_clay_risk_indicators,
        label="Retrait-gonflement des argiles (RGA)",
        category="environment_risks",
        levels=_COMMUNE_ONLY,
        dimensions=(),
        default_dimensions={},
        method=(
            "ClimaScore / BRGM / BD TOPO (carte 2026). Nombre de bâtiments recensés, parts en "
            "aléa fort, moyen, faible ou nul et classe communale dominante d'exposition au "
            "retrait-gonflement des argiles."
        ),
        limits=(
            "Couvre les communes de France métropolitaine présentes dans la carte 2026 : "
            "l'absence de ligne signifie que la commune n'est pas couverte. L'indicateur "
            "communal ne remplace pas une étude de sol à la parcelle."
        ),
    ),
    ThemeSpec(
        code="seismic_tri",
        table=t_seismic_tri_indicators,
        label="Zonage sismique et inondations TRI (Géorisques)",
        category="environment_risks",
        levels=_COMMUNE_ONLY,
        dimensions=(),
        default_dimensions={},
        method=(
            "API Géorisques. Classe réglementaire de sismicité (1 à 5), libellé officiel, "
            "appartenance à un territoire à risque important d'inondation (TRI) et nombre de "
            "TRI couvrant la commune."
        ),
        limits=(
            "Données communales : seismic_zone est vide lorsqu'aucun zonage sismique n'est "
            "publié pour la commune. L'appartenance à un TRI ne vaut pas exposition d'un "
            "terrain précis."
        ),
    ),
    ThemeSpec(
        code="radon",
        table=t_radon_indicators,
        label="Potentiel radon (IRSN)",
        category="environment_risks",
        levels=_LOCAL_LEVELS,
        dimensions=(),
        default_dimensions={},
        method=(
            "Zonage réglementaire de l'IRSN (arrêté du 27 juin 2018). Classe communale de "
            "potentiel radon de 1 (faible) à 3 (significatif)."
        ),
        limits=(
            "Une classe ne se somme pas : aucune agrégation au-dessus de la commune. Paris, "
            "Lyon et Marseille sont zonés par arrondissement et les communes créées depuis 2018 "
            "sous un nouveau code peuvent ne pas avoir de ligne."
        ),
    ),
    ThemeSpec(
        code="water",
        table=t_water_indicators,
        label="Qualité de l'eau potable (Contrôle sanitaire)",
        category="environment_risks",
        levels=_COMMUNE_ONLY,
        dimensions=(),
        default_dimensions={},
        method=(
            "Contrôle sanitaire de l'eau distribuée (ministère chargé de la santé). Réseaux "
            "desservant la commune, prélèvements dédoublonnés par référence, non-conformités "
            "bactériologiques et physico-chimiques, et dérogations."
        ),
        limits=(
            "Un prélèvement décrit un réseau et non une commune : aucune agrégation au-dessus "
            "de la commune pour éviter le double comptage."
        ),
    ),
    ThemeSpec(
        code="coastline",
        table=t_coastline_indicators,
        label="Recul du trait de côte",
        category="environment_risks",
        levels=_COMMUNE_ONLY,
        dimensions=(),
        default_dimensions={},
        method=(
            "Liste fermée des communes inscrites au décret sur le recul du trait de côte "
            "(décret 2026-95), avec l'année du premier décret d'inscription."
        ),
        limits=(
            "Indique uniquement l'inscription réglementaire au décret et ne mesure pas "
            "l'ampleur physique du recul. Chaque commune du COG a une ligne (false si non "
            "inscrite)."
        ),
    ),
    ThemeSpec(
        code="consumption",
        table=t_consumption_indicators,
        label="Consommation d'électricité et de gaz (ORE)",
        category="environment_risks",
        levels=_COMMUNE_ONLY,
        dimensions=(),
        default_dimensions={},
        method=(
            "Agence ORE, secteur résidentiel (catégorie RES). Nombre de sites, consommation en "
            "MWh et nombre de mailles masquées par secret statistique, pour l'électricité et le "
            "gaz."
        ),
        limits=(
            "Toutes colonnes vides : commune non desservie ; valeurs vides avec mailles "
            "masquées : desservie mais secrète ; avec mailles masquées > 0, la consommation "
            "est un minimum. Comparer deux communes la même année (effet météo). Aucune "
            "agrégation au-dessus de la commune."
        ),
    ),
    ThemeSpec(
        code="land_cover",
        table=t_land_cover_indicators,
        label="Occupation du sol (CORINE Land Cover)",
        category="territory",
        levels=_NO_ARRONDISSEMENT,
        dimensions=(),
        default_dimensions={},
        method=(
            "CORINE Land Cover (2018). Surfaces en hectares par grand poste d'occupation du "
            "sol : territoires artificialisés, agricoles, forêts et milieux semi-naturels, "
            "zones humides et surfaces en eau."
        ),
        limits=(
            "Ne détecte pas les objets de moins de 25 ha (bâti diffus sous-estimé). Quelques "
            "communes rétablies depuis 2016 et les territoires contenant des zones sans donnée "
            "(Guyane) ne sont pas publiés."
        ),
    ),
    ThemeSpec(
        code="addresses",
        table=t_addresses_indicators,
        label="Adresses et voies (BAN)",
        category="territory",
        levels=_ALL_LEVELS,
        dimensions=(),
        default_dimensions={},
        method=(
            "Base Adresse Nationale (BAN). Nombre d'adresses uniques, nombre de voies et nombre "
            "d'adresses certifiées par la commune, sommés à tous les niveaux."
        ),
        limits=(
            "Une voie à cheval sur deux arrondissements de Paris, Lyon ou Marseille est comptée "
            "dans chacun. La part d'adresses certifiées se calcule à la lecture."
        ),
    ),
)

THEME_REGISTRY: dict[ThemeCode, ThemeSpec] = {spec.code: spec for spec in THEME_SPECS}


async def get_publications(
    connection: AsyncConnection, scopes: Sequence[str] | None = None
) -> dict[str, RowMapping]:
    """Return active publications in the current geography vintage, keyed by scope."""
    statement = select(
        t_publications.c.id,
        t_publications.c.scope,
        t_publications.c.geography_version,
        t_publications.c.published_at,
    ).where(
        t_publications.c.status == "published",
        t_publications.c.geography_version == CURRENT_VINTAGE,
    )
    if scopes is not None:
        statement = statement.where(t_publications.c.scope.in_(scopes))
    rows = (await connection.execute(statement)).mappings().all()
    return {row["scope"]: row for row in rows}


async def get_datasets_by_publications(
    connection: AsyncConnection, publication_ids: Sequence[int]
) -> dict[int, list[RowMapping]]:
    """Return bronze dataset versions attached to each publication id."""
    if not publication_ids:
        return {}
    statement = (
        select(
            t_publication_datasets.c.publication_id,
            t_datasets.c.source_code,
            t_datasets.c.version,
            t_datasets.c.collected_at,
        )
        .join(t_publication_datasets, t_publication_datasets.c.dataset_id == t_datasets.c.id)
        .where(t_publication_datasets.c.publication_id.in_(publication_ids))
        .order_by(t_datasets.c.source_code, t_datasets.c.version)
    )
    grouped: dict[int, list[RowMapping]] = {}
    for row in (await connection.execute(statement)).mappings().all():
        grouped.setdefault(row["publication_id"], []).append(row)
    return grouped


async def get_years_by_publications(
    connection: AsyncConnection,
    entries: Sequence[tuple[ThemeSpec, int, str]],
) -> dict[ThemeCode, list[int]]:
    """Return distinct years (newest first) for multiple theme publications in one query."""
    if not entries:
        return {}
    branches = [
        select(
            cast(literal(spec.code), Text).label("theme"),
            spec.table.c.year.label("year"),
        )
        .where(
            spec.table.c.publication_id == publication_id,
            spec.table.c.geography_version == geography_version,
        )
        .group_by(spec.table.c.year)
        for spec, publication_id, geography_version in entries
    ]
    statement: Any = branches[0] if len(branches) == 1 else union_all(*branches)
    grouped: dict[ThemeCode, list[int]] = {spec.code: [] for spec, _, _ in entries}
    for row in (await connection.execute(statement)).mappings().all():
        grouped[row["theme"]].append(int(row["year"]))
    for years in grouped.values():
        years.sort(reverse=True)
    return grouped


async def get_years(
    connection: AsyncConnection,
    spec: ThemeSpec,
    publication_id: int,
    geography_version: str,
) -> list[int]:
    """Return distinct years published for a theme release, newest first."""
    by_theme = await get_years_by_publications(
        connection, ((spec, publication_id, geography_version),)
    )
    return by_theme[spec.code]


async def get_definitions(
    connection: AsyncConnection, themes: Sequence[str] | None = None
) -> Sequence[RowMapping]:
    """Return indicator definitions joined with their source metadata."""
    statement = (
        select(
            t_indicators.c.theme,
            t_indicators.c.code,
            t_indicators.c.label,
            t_indicators.c.unit,
            t_indicators.c.definition,
            func.jsonb_build_object(
                "code",
                t_sources.c.code,
                "name",
                t_sources.c.name,
                "publisher",
                t_sources.c.publisher,
                "license",
                t_sources.c.license,
                "homepage_url",
                t_sources.c.homepage_url,
            ).label("source"),
        )
        .join(t_sources, t_sources.c.code == t_indicators.c.source_code)
        .order_by(t_indicators.c.theme, t_indicators.c.code)
    )
    if themes is not None:
        statement = statement.where(t_indicators.c.theme.in_(themes))
    return (await connection.execute(statement)).mappings().all()


def observation_selection(
    spec: ThemeSpec,
    filters: ThemeIndicatorFilters,
    publication_id: int,
    geography_version: str,
) -> Select[Any]:
    """Build the filtered selection for any indicator theme before sort, count or pagination."""
    table = spec.table
    selection = select(*spec.selectable_columns).where(
        table.c.publication_id == publication_id,
        table.c.geography_version == geography_version,
    )
    for column_name, value in (
        ("level", filters.level),
        ("code", filters.code),
        ("year", filters.year),
    ):
        if value is not None:
            selection = selection.where(table.c[column_name] == value)
    if filters.codes:
        selection = selection.where(table.c.code.in_(filters.codes))
    dimension_values = {
        "dwelling_type": filters.dwelling_type,
        "sale_type": filters.sale_type,
        "segment": filters.segment,
    }
    for dimension in spec.dimensions:
        dim_value = dimension_values.get(dimension)
        if dim_value is not None:
            selection = selection.where(table.c[dimension] == dim_value)
    return selection


async def list_observations(
    connection: AsyncConnection,
    spec: ThemeSpec,
    filters: ThemeIndicatorFilters,
    publication_id: int,
    geography_version: str,
    limit: int,
    offset: int,
) -> tuple[Sequence[RowMapping], int]:
    """Return one paginated page of observations and the total matching row count."""
    table = spec.table
    selection = observation_selection(spec, filters, publication_id, geography_version)
    sort_column = spec.sort_columns[filters.sort]
    ordered_sort = sort_column.asc() if filters.order == "asc" else sort_column.desc()
    tie_breakers = (
        table.c.level,
        table.c.code,
        table.c.year,
        *(table.c[dim] for dim in spec.dimensions),
    )
    ordered = selection.order_by(ordered_sort.nulls_last(), *tie_breakers)
    return await read_page(connection, ordered, limit, offset)


async def observations_for_codes(
    connection: AsyncConnection,
    spec: ThemeSpec,
    filters: ThemeIndicatorFilters,
    publication_id: int,
    geography_version: str,
    codes: list[str],
) -> Sequence[RowMapping]:
    """Return matching observations for a small list of territory codes."""
    table = spec.table
    statement = observation_selection(spec, filters, publication_id, geography_version).where(
        table.c.code.in_(codes)
    )
    return (await connection.execute(statement)).mappings().all()


async def territory_observations_batch(
    connection: AsyncConnection,
    entries: Sequence[tuple[ThemeSpec, int, str]],
    level: TerritoryLevel,
    code: str,
    year: int | None,
) -> dict[ThemeCode, list[RowMapping]]:
    """Return observations across multiple published themes for one territory in one query."""
    if not entries:
        return {}
    branches = []
    for spec, publication_id, geography_version in entries:
        table = spec.table
        base_conditions = (
            table.c.publication_id == publication_id,
            table.c.geography_version == geography_version,
            table.c.level == level,
            table.c.code == code,
        )
        if year is not None:
            period = table.c.year == year
        elif spec.dimensions:
            dimensions = [table.c[dim] for dim in spec.dimensions]
            latest = (
                select(*dimensions, func.max(table.c.year))
                .where(*base_conditions)
                .group_by(*dimensions)
            )
            period = tuple_(*dimensions, table.c.year).in_(latest)
        else:
            period = table.c.year == (
                select(func.max(table.c.year)).where(*base_conditions).scalar_subquery()
            )
        dim_pairs: list[Any] = []
        for dim in spec.dimensions:
            dim_pairs.extend((cast(literal(dim), Text), table.c[dim]))
        val_pairs: list[Any] = []
        for col_name in spec.value_columns:
            val_pairs.extend((cast(literal(col_name), Text), table.c[col_name]))
        branches.append(
            select(
                cast(literal(spec.code), Text).label("theme"),
                table.c.code.label("code"),
                table.c.level.label("level"),
                table.c.year.label("year"),
                func.jsonb_build_object(*dim_pairs).label("dimensions"),
                func.jsonb_build_object(*val_pairs).label("values"),
            ).where(*base_conditions, period)
        )
    statement: Any = branches[0] if len(branches) == 1 else union_all(*branches)
    grouped: dict[ThemeCode, list[RowMapping]] = {spec.code: [] for spec, _, _ in entries}
    for row in (await connection.execute(statement)).mappings().all():
        grouped[row["theme"]].append(row)
    return grouped
