# Architecture de COMPTA PRO MAROC

## Portée

L’application sert un seul cabinet sur un seul ordinateur. Un compte comptable protège plusieurs dossiers société. Elle fonctionne sans serveur de base de données, service cloud ou connexion réseau; le serveur HTTP est limité à l’interface loopback de l’ordinateur.

La phase actuelle conserve le module **Gestion des sociétés**. Elle n’ajoute aucun traitement comptable ni aucune règle fiscale.

## Couches

- `app/routers/` contient les routes FastAPI et les formulaires Jinja2 pour les sociétés, l’accès local et les sauvegardes.
- `app/services/` contient les règles de cycle de vie des sociétés, l’authentification et les opérations de sauvegarde/restauration.
- `app/repositories/` contient les requêtes SQLite paramétrées du module sociétés.
- `app/models/` contient la validation Pydantic des champs de société.
- `app/database.py` initialise le schéma, active WAL et les clés étrangères, et contrôle les connexions dans le processus.
- `database/schema.sql` crée les tables avec `IF NOT EXISTS`, ce qui permet d’ajouter les nouvelles tables sans recréer les dossiers existants.
- `app/templates/` et `app/static/` contiennent l’interface française et ses styles.

## Données

La base par défaut est enregistrée dans le dossier de données de l’utilisateur. `COMPTA_DATA_DIR` permet de déplacer ce dossier et `COMPTA_DB_PATH` de choisir un fichier SQLite précis. Au premier démarrage après la mise à jour, les anciennes données de `database/` sont copiées vers ce nouvel emplacement et conservées à l’ancien endroit en secours. ICE, IF, RC et TP sont des colonnes `TEXT` et leurs valeurs ne sont pas transformées en nombres. Les sociétés sont conservées après désactivation et un trigger interdit leur suppression définitive.

Le dossier actif est stocké dans la session signée de l’unique navigateur local. Les sessions du navigateur ne partagent pas ce choix. Aucune table de mouvements comptables n’existe dans cette phase; les futures tables liées à une société devront porter une clé étrangère `company_id` et filtrer chaque lecture et écriture avec le dossier actif.

## Exécution

L’application requiert Python 3.10 ou une version plus récente et utilise FastAPI, SQLite, Jinja2 et Pydantic. Elle est lancée avec un seul processus Uvicorn, lié à `127.0.0.1`. SQLite reste le seul stockage applicatif.

`launcher.py` prépare l’environnement Python, démarre une seule instance liée à `127.0.0.1`, choisit un port disponible et configure le démarrage automatique de la session utilisateur. Les outils de diffusion créent l’archive source et les builds PyInstaller pour Windows et macOS. Voir [l’installation Linux](installation-linux.md) et [la préparation de diffusion](release-checklist.md).
