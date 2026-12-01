# Comptes et autorisations

| Fonction                                      | Visiteur | Utilisateur connecté | Administrateur |
| --------------------------------------------- | -------- | -------------------- | -------------- |
| Explorer les données et comparer              | Oui      | Oui                  | Oui            |
| Créer, retrouver et supprimer ses sauvegardes | Non      | Oui                  | Oui            |
| Consulter les sauvegardes d'un autre compte   | Non      | Non                  | Non            |
| Exporter les données de l'exploration         | Non      | Oui                  | Oui            |
| Consulter le suivi et relancer un traitement  | Non      | Non                  | Oui            |

## Configuration Clerk

1. Dans `apps/web/.env`, ajouter `VITE_CLERK_PUBLISHABLE_KEY` avec la clé publique Clerk.
2. Dans `apps/api/.env`, ajouter `CLERK_JWT_KEY` avec la clé publique JWT PEM
   de la même instance, puis `CLERK_ISSUER` avec l'origine exacte indiquée
   par la claim `iss` des jetons. Une chaîne entre guillemets avec des
   `\n` permet d'écrire le PEM sur une ligne.
3. Renseigner `CLERK_AUTHORIZED_PARTIES` avec les origines exactes du frontend,
   séparées par des virgules. Si le navigateur appelle l'API sur une
   origine distincte, renseigner aussi `CORS_ALLOWED_ORIGINS`.
4. Dans Clerk, personnaliser le **jeton de session** avec la claim
   `"homepedia_role": "{{user.public_metadata.homepedia_role}}"`.
   Un responsable de l'instance Clerk peut définir
   `{"homepedia_role":"admin"}` dans les métadonnées publiques de l'utilisateur.
   Les changements de rôle s'appliquent lors de l'émission d'un nouveau jeton.

L'exploration publique fonctionne sans configuration Clerk. FastAPI vérifie via
le SDK Clerk les jetons transmis dans l'en-tête `Authorization: Bearer …`.
Il renvoie 401 pour un jeton manquant, invalide ou expiré, et 403 quand un
utilisateur connecté demande une action réservée aux administrateurs.
Supabase Auth reste désactivé.

Les sauvegardes portent les paramètres de l'explorateur (filtres, communes,
période et vue). La restauration remet ces paramètres dans l'URL et recharge
les données actuellement publiées. L'API prend le propriétaire dans le
jeton vérifié et renvoie 404 si la sauvegarde demandée n'appartient pas au
compte. Le navigateur conserve ce cache en mémoire, dans un espace lié à la
session Clerk, et le vide à la déconnexion, au changement de session ou
lorsque l'API refuse une session expirée.

[Configuration des claims de session Clerk](https://clerk.com/docs/guides/sessions/customize-session-tokens) ·
[Vérification des jetons Clerk](https://clerk.com/docs/guides/sessions/manual-jwt-verification)
