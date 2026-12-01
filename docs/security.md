# Sécurité locale

## Compte unique

Lors de la première ouverture, l’écran de configuration crée le compte comptable unique (`comptable`). Choisissez un mot de passe d’au moins 12 caractères. Seul un hash scrypt avec un sel aléatoire est enregistré dans SQLite; le mot de passe en clair n’est pas conservé. La récupération d’un mot de passe oublié se fait en restaurant une sauvegarde antérieure, ou en suivant une procédure administrative hors ligne.

## Sessions et formulaires

Les sessions utilisent le middleware signé de Starlette, un cookie `HttpOnly`, `SameSite=Strict` et une durée de 12 heures. La clé est chargée depuis `COMPTA_SESSION_SECRET` si sa longueur atteint 32 caractères. Sinon, la première exécution crée `.session_secret` dans le dossier de données de l’utilisateur et la réutilise après redémarrage. Sauvegardez ce fichier séparément si vous devez conserver les sessions après une réinstallation; le perdre déconnecte les navigateurs mais n’empêche pas la connexion au compte.

Tous les formulaires qui modifient les données exigent un jeton CSRF lié à la session. Le cookie signé ne contient que l’état de session nécessaire (authentification, jeton CSRF et identifiant du dossier actif), pas le mot de passe.

## Réseau et configuration

Le middleware refuse les clients dont l’adresse distante n’est pas loopback. Lancez Uvicorn sur `127.0.0.1` et ne publiez pas le port par un proxy ou un tunnel. L’application ne requiert aucun accès réseau.

La base SQLite et ses sauvegardes ne sont pas chiffrées. Protégez le compte utilisateur qui possède les fichiers, activez le chiffrement du disque si la machine le permet, et gardez les supports USB sous contrôle. `COMPTA_HTTPS_ONLY=1` convient à une terminaison HTTPS locale; ne l’activez pas pour l’URL HTTP locale simple.

## Limites

La protection réseau suppose un lancement local direct et un seul processus d’application. La base ne remplace pas les permissions du système d’exploitation. Le compte unique n’a pas de rôles ni d’authentification externe, conformément au déploiement prévu.
