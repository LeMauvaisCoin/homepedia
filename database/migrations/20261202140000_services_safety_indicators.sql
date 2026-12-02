-- Recorded crime, school social position index, access to general
-- practitioners, fibre coverage, radon potential and condominiums, LEM-18.

insert into public.sources (code, name, publisher, license, homepage_url)
values
  ('delinquance', 'Délinquance enregistrée par la police et la gendarmerie',
   'Ministère de l''Intérieur (SSMSI)', 'Licence Ouverte 2.0',
   'https://www.data.gouv.fr/datasets/bases-statistiques-communale-departementale-et-regionale-de-la-delinquance-enregistree-par-la-police-et-la-gendarmerie-nationales'),
  ('ips-ecoles', 'Indices de position sociale des écoles', 'Ministère de l''Éducation nationale',
   'Licence Ouverte 2.0', 'https://data.education.gouv.fr/explore/dataset/fr-en-ips-ecoles-ap2022'),
  ('ips-colleges', 'Indices de position sociale des collèges',
   'Ministère de l''Éducation nationale', 'Licence Ouverte 2.0',
   'https://data.education.gouv.fr/explore/dataset/fr-en-ips-colleges-ap2023'),
  ('apl-medecins', 'Accessibilité potentielle localisée aux médecins généralistes', 'DREES',
   'Licence Ouverte 2.0',
   'https://data.drees.solidarites-sante.gouv.fr/explore/dataset/530_l-accessibilite-potentielle-localisee-apl/'),
  ('arcep-fibre', 'Déploiements de la fibre optique par commune', 'Arcep', 'Licence Ouverte 2.0',
   'https://www.data.gouv.fr/datasets/le-marche-du-haut-et-tres-haut-debit-fixe-deploiements'),
  ('radon', 'Potentiel radon des communes', 'IRSN', 'Licence Ouverte 2.0',
   'https://www.data.gouv.fr/datasets/connaitre-le-potentiel-radon-de-ma-commune'),
  ('rnic', 'Registre national d''immatriculation des copropriétés', 'Anah',
   'Licence Ouverte 2.0',
   'https://www.data.gouv.fr/datasets/registre-national-dimmatriculation-des-coproprietes');

insert into public.indicators (theme, code, label, unit, definition, source_code)
values
  ('crime', 'population', 'Population de référence', 'habitants',
   'Population utilisée par le ministère pour calculer les taux pour mille habitants.',
   'delinquance'),
  ('crime', 'domestic_violence', 'Violences physiques intrafamiliales', 'victimes par an',
   'Victimes de violences physiques dans le cadre familial, enregistrées dans la commune où les faits ont eu lieu. Vide quand le nombre, trop faible, n''est pas diffusé.',
   'delinquance'),
  ('crime', 'other_violence', 'Violences physiques hors cadre familial', 'victimes par an',
   'Victimes de violences physiques hors du cadre familial. Vide si non diffusé.',
   'delinquance'),
  ('crime', 'sexual_violence', 'Violences sexuelles', 'victimes par an',
   'Victimes de violences sexuelles. Vide si non diffusé.', 'delinquance'),
  ('crime', 'armed_robberies', 'Vols avec armes', 'infractions par an',
   'Vols commis avec une arme. Vide si non diffusé.', 'delinquance'),
  ('crime', 'violent_thefts', 'Vols violents sans arme', 'infractions par an',
   'Vols avec violence commis sans arme. Vide si non diffusé.', 'delinquance'),
  ('crime', 'thefts', 'Vols sans violence contre des personnes', 'victimes entendues par an',
   'Vols sans violence dont une personne est victime. Vide si non diffusé.', 'delinquance'),
  ('crime', 'burglaries', 'Cambriolages de logement', 'infractions par an',
   'Cambriolages de résidences principales et secondaires. Vide si non diffusé.',
   'delinquance'),
  ('crime', 'vehicle_thefts', 'Vols de véhicule', 'véhicules par an',
   'Véhicules volés. Vide si non diffusé.', 'delinquance'),
  ('crime', 'thefts_from_vehicles', 'Vols dans les véhicules', 'véhicules par an',
   'Véhicules dans lesquels un vol a été commis. Vide si non diffusé.', 'delinquance'),
  ('crime', 'vehicle_accessory_thefts', 'Vols d''accessoires sur véhicules', 'véhicules par an',
   'Véhicules sur lesquels un accessoire a été volé. Vide si non diffusé.', 'delinquance'),
  ('crime', 'vandalism', 'Destructions et dégradations volontaires', 'infractions par an',
   'Destructions et dégradations volontaires de biens. Vide si non diffusé.', 'delinquance'),
  ('crime', 'fraud', 'Escroqueries et fraudes aux moyens de paiement', 'victimes par an',
   'Victimes d''escroqueries et de fraudes aux moyens de paiement. Vide si non diffusé.',
   'delinquance'),
  ('crime', 'drug_trafficking', 'Trafic de stupéfiants', 'mis en cause par an',
   'Personnes mises en cause pour trafic de stupéfiants : reflète aussi l''activité des services. Vide si non diffusé.',
   'delinquance'),
  ('crime', 'drug_use', 'Usage de stupéfiants', 'mis en cause par an',
   'Personnes mises en cause pour usage de stupéfiants. Vide si non diffusé.',
   'delinquance'),
  ('crime', 'drug_use_fines', 'Usage de stupéfiants : amendes forfaitaires', 'mis en cause par an',
   'Personnes mises en cause pour usage de stupéfiants par amende forfaitaire délictuelle. Vide si non diffusé.',
   'delinquance'),
  ('primary_schools', 'schools', 'Écoles', 'écoles',
   'Écoles publiques et privées sous contrat de la commune qui figurent dans le fichier des IPS.',
   'ips-ecoles'),
  ('primary_schools', 'public_schools', 'Écoles publiques', 'écoles',
   'Écoles du secteur public.', 'ips-ecoles'),
  ('primary_schools', 'schools_with_ips', 'Écoles avec un IPS', 'écoles',
   'Écoles dont l''IPS est publié ; les autres ont trop peu d''élèves.', 'ips-ecoles'),
  ('primary_schools', 'mean_ips', 'IPS moyen des écoles', 'indice',
   'Moyenne des indices de position sociale des écoles de la commune, sans pondération par les effectifs. Plus l''indice est élevé, plus les familles des élèves sont favorisées ; la moyenne nationale est proche de 105.',
   'ips-ecoles'),
  ('primary_schools', 'lowest_ips', 'IPS le plus bas', 'indice',
   'IPS de l''école la moins favorisée de la commune.', 'ips-ecoles'),
  ('primary_schools', 'highest_ips', 'IPS le plus haut', 'indice',
   'IPS de l''école la plus favorisée de la commune.', 'ips-ecoles'),
  ('middle_schools', 'schools', 'Collèges', 'collèges',
   'Collèges publics et privés sous contrat de la commune qui figurent dans le fichier des IPS.',
   'ips-colleges'),
  ('middle_schools', 'public_schools', 'Collèges publics', 'collèges',
   'Collèges du secteur public.', 'ips-colleges'),
  ('middle_schools', 'schools_with_ips', 'Collèges avec un IPS', 'collèges',
   'Collèges dont l''IPS est publié.', 'ips-colleges'),
  ('middle_schools', 'mean_ips', 'IPS moyen des collèges', 'indice',
   'Moyenne des indices de position sociale des collèges de la commune, sans pondération par les effectifs.',
   'ips-colleges'),
  ('middle_schools', 'lowest_ips', 'IPS le plus bas', 'indice',
   'IPS du collège le moins favorisé de la commune.', 'ips-colleges'),
  ('middle_schools', 'highest_ips', 'IPS le plus haut', 'indice',
   'IPS du collège le plus favorisé de la commune.', 'ips-colleges'),
  ('medical_access', 'apl', 'Accessibilité aux médecins généralistes',
   'consultations par an et par habitant',
   'Accessibilité potentielle localisée : consultations de médecine générale accessibles par an et par habitant, compte tenu de l''âge de la population et de l''offre et de la demande des communes voisines. Au-dessus de la commune, moyenne pondérée par la population standardisée.',
   'apl-medecins'),
  ('medical_access', 'apl_under_65', 'Accessibilité aux médecins de 65 ans et moins',
   'consultations par an et par habitant',
   'Même indicateur, limité à l''offre des médecins de 65 ans et moins : ce qui restera après les départs en retraite proches.',
   'apl-medecins'),
  ('medical_access', 'population', 'Population', 'habitants',
   'Population retenue par la DREES pour le millésime.', 'apl-medecins'),
  ('fibre', 'premises', 'Locaux', 'locaux',
   'Logements et locaux professionnels à raccorder, estimés par l''Arcep.', 'arcep-fibre'),
  ('fibre', 'fibre_premises', 'Locaux raccordables à la fibre', 'locaux',
   'Locaux qu''un réseau de fibre optique jusqu''à l''abonné peut raccorder. Le taux de couverture est ce nombre divisé par celui des locaux.',
   'arcep-fibre'),
  ('radon', 'radon_class', 'Potentiel radon', 'classe de 1 à 3',
   'Zone à potentiel radon de la commune : 1 faible, 2 faible avec des facteurs géologiques qui facilitent le transfert vers les bâtiments, 3 significatif. Le zonage vaut pour toute la commune.',
   'radon'),
  ('condominiums', 'condominiums', 'Copropriétés immatriculées', 'copropriétés',
   'Copropriétés inscrites au registre national. L''immatriculation est obligatoire mais déclarative.',
   'rnic'),
  ('condominiums', 'dwelling_lots', 'Lots d''habitation en copropriété', 'lots',
   'Lots à usage d''habitation déclarés par les copropriétés immatriculées.', 'rnic'),
  ('condominiums', 'large_condominiums', 'Copropriétés de 50 logements et plus', 'copropriétés',
   'Copropriétés qui déclarent au moins 50 lots d''habitation.', 'rnic'),
  ('condominiums', 'built_before_1949', 'Copropriétés construites avant 1949', 'copropriétés',
   'Copropriétés dont la période de construction déclarée est antérieure à 1949. La période n''est pas renseignée pour près d''un quart des copropriétés.',
   'rnic'),
  ('condominiums', 'without_manager', 'Copropriétés sans mandat de syndic en cours',
   'copropriétés',
   'Copropriétés sans mandat de syndic déclaré, ou dont le mandat a expiré sans successeur déclaré.',
   'rnic');

-- One row per commune or arrondissement and year. A null count is not
-- published by the ministry (too small). No level above the commune.
create table public.crime_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null check (level in ('commune', 'arrondissement')),
  code text not null,
  year integer not null,
  population integer,
  domestic_violence integer check (domestic_violence >= 0),
  other_violence integer check (other_violence >= 0),
  sexual_violence integer check (sexual_violence >= 0),
  armed_robberies integer check (armed_robberies >= 0),
  violent_thefts integer check (violent_thefts >= 0),
  thefts integer check (thefts >= 0),
  burglaries integer check (burglaries >= 0),
  vehicle_thefts integer check (vehicle_thefts >= 0),
  thefts_from_vehicles integer check (thefts_from_vehicles >= 0),
  vehicle_accessory_thefts integer check (vehicle_accessory_thefts >= 0),
  vandalism integer check (vandalism >= 0),
  fraud integer check (fraud >= 0),
  drug_trafficking integer check (drug_trafficking >= 0),
  drug_use integer check (drug_use >= 0),
  drug_use_fines integer check (drug_use_fines >= 0),
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);

-- One row per commune or arrondissement with a school in the file, and per
-- school year (`year` is the year it starts). The IPS columns are null when
-- no school of the commune has a published IPS.
create table public.primary_schools_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null check (level in ('commune', 'arrondissement')),
  code text not null,
  year integer not null,
  schools integer not null check (schools > 0),
  public_schools integer not null check (public_schools between 0 and schools),
  schools_with_ips integer not null check (schools_with_ips between 0 and schools),
  mean_ips numeric(5, 1),
  lowest_ips numeric(5, 1),
  highest_ips numeric(5, 1),
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code),
  check ((mean_ips is null) = (schools_with_ips = 0))
);

create table public.middle_schools_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null check (level in ('commune', 'arrondissement')),
  code text not null,
  year integer not null,
  schools integer not null check (schools > 0),
  public_schools integer not null check (public_schools between 0 and schools),
  schools_with_ips integer not null check (schools_with_ips between 0 and schools),
  mean_ips numeric(5, 1),
  lowest_ips numeric(5, 1),
  highest_ips numeric(5, 1),
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code),
  check ((mean_ips is null) = (schools_with_ips = 0))
);

-- One row per territory and year. No national row: the source leaves Mayotte out.
create table public.medical_access_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null check (level in ('region', 'departement', 'commune', 'arrondissement')),
  code text not null,
  year integer not null,
  apl numeric(6, 3) check (apl >= 0),
  apl_under_65 numeric(6, 3) check (apl_under_65 >= 0),
  population integer not null check (population >= 0),
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);

-- One row per territory. `year` is the year of the quarterly file.
create table public.fibre_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null
    check (level in ('national', 'region', 'departement', 'commune', 'arrondissement')),
  code text not null,
  year integer not null,
  premises integer not null check (premises >= 0),
  fibre_premises integer not null check (fibre_premises >= 0),
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);

-- One row per commune or arrondissement of the zoning. A territory without a
-- row is not in the file: a commune created since, or Paris, Lyon and
-- Marseille, zoned by arrondissement.
create table public.radon_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null check (level in ('commune', 'arrondissement')),
  code text not null,
  year integer not null,
  radon_class integer not null check (radon_class between 1 and 3),
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);

-- One row per territory of the COG: a commune without a registered
-- condominium has true zeros. `year` is the year of the extract.
create table public.condominiums_indicators (
  publication_id bigint not null references public.publications (id) on delete cascade,
  geography_version text not null,
  level text not null
    check (level in ('national', 'region', 'departement', 'commune', 'arrondissement')),
  code text not null,
  year integer not null,
  condominiums integer not null check (condominiums >= 0),
  dwelling_lots integer not null check (dwelling_lots >= 0),
  large_condominiums integer not null check (large_condominiums between 0 and condominiums),
  built_before_1949 integer not null check (built_before_1949 between 0 and condominiums),
  without_manager integer not null check (without_manager between 0 and condominiums),
  primary key (publication_id, level, code, year),
  foreign key (geography_version, level, code)
    references public.territories (geography_version, level, code)
);

alter table public.crime_indicators enable row level security;
alter table public.primary_schools_indicators enable row level security;
alter table public.middle_schools_indicators enable row level security;
alter table public.medical_access_indicators enable row level security;
alter table public.fibre_indicators enable row level security;
alter table public.radon_indicators enable row level security;
alter table public.condominiums_indicators enable row level security;
