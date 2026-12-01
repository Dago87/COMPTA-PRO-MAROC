# Gestion des sociétés

## Démarrage local

Depuis la racine du projet, installez les dépendances et démarrez l’application :

```bash
python launcher.py install
python launcher.py run
```

La page de gestion est disponible à `/companies`. Après avoir enregistré une société, utilisez **Ouvrir le dossier** dans sa ligne pour afficher sa fiche et la sélectionner comme dossier actif. Le nom du dossier actif reste accessible depuis la barre supérieure. La fiche actuelle contient les informations administratives de l’entreprise ; elle ne stocke pas encore de pièces jointes ni d’écritures comptables.

La base est initialisée au premier démarrage dans le dossier de données de l’utilisateur. Lors de la première ouverture, créez le mot de passe du compte comptable unique. Consultez [les instructions d’installation Linux](installation-linux.md).

## Configuration

- `COMPTA_DB_PATH` permet de choisir un autre chemin SQLite. Un chemin relatif est résolu depuis le dossier de données.
- `COMPTA_DATA_DIR` permet de choisir le dossier où l’application conserve la base, le secret, les sauvegardes et les journaux.
- `COMPTA_SESSION_SECRET` permet de fournir une clé de signature d’au moins 32 caractères. Sans cette variable, une clé aléatoire est créée une fois dans le dossier de données de l’utilisateur.
- `COMPTA_HTTPS_ONLY=1` active l’attribut `Secure` du cookie de session pour un déploiement HTTPS.

Les variables de configuration sont lues dans l’environnement du processus, pas dans un fichier `.env`.

## Données et conservation

Les champs ICE, IF, RC et TP sont enregistrés comme texte. L’application ne vérifie ni leur structure ni des règles juridiques ou fiscales. La forme juridique est libre.

La désactivation change le statut de la société et conserve sa ligne. Une protection SQLite bloque également la suppression définitive d’une société. Les futures tables comptables doivent référencer `companies.id` par une clé étrangère `company_id`, utiliser `ON DELETE RESTRICT` et filtrer leurs requêtes par l’identifiant du dossier actif. Voir aussi [le système de sauvegarde](backup-system.md).
