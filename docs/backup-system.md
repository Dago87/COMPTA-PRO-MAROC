# Système de sauvegarde

## Sauvegardes locales

Au démarrage, l’application crée une sauvegarde locale vérifiée, puis en planifie une autre toutes les 24 heures. Le délai repart au démarrage de l’application. Le bouton **Créer une sauvegarde** lance une copie immédiate. Le dossier par défaut est `backups/` dans le dossier de données utilisateur; `COMPTA_LOCAL_BACKUP_DIR` permet de le déplacer. Les fichiers utilisent une date UTC dans leur nom. La rétention locale par défaut garde les 30 dernières journées, avec au plus une sauvegarde normale par journée. Cinq copies de sécurité avant restauration sont gardées en plus.

Chaque fichier est créé par l’API de sauvegarde en ligne de SQLite, puis contrôlé avec `PRAGMA integrity_check`. Cette API copie un instantané cohérent même lorsque la base utilise le journal WAL. SQLite documente [l’API `Connection.backup()` de Python](https://docs.python.org/3.13/library/sqlite3.html) et [le fonctionnement du journal WAL](https://www.sqlite.org/wal.html).

## Copie sur disque USB

Dans **Sauvegardes > Configuration**, renseignez le chemin absolu du dossier destiné au disque USB, par exemple `/media/comptable/SAUVEGARDE/COMPTA-PRO` sous Linux ou `E:\COMPTA-PRO` sous Windows. Le chemin est enregistré dans la base. Un chemin vide désactive la copie externe.

Une copie USB n’est écrite que si le chemin se trouve sur un système de fichiers monté et accessible en écriture. L’application signale l’absence du support sans copier dans un dossier local de remplacement. Quand le support est disponible, les sauvegardes vérifiées sont copiées et contrôlées à nouveau. Le planificateur copie au plus une fois par mois; le bouton manuel force une nouvelle copie. La rétention USB conserve au plus 12 mois distincts par défaut.

Le point de montage et le disque USB doivent être accessibles en écriture par le compte qui exécute l’application. Connectez le disque avant la sauvegarde manuelle. L’interface affiche le dernier succès enregistré même si le disque est déconnecté; la restauration depuis USB reste désactivée tant qu’il n’est pas disponible.

## Configuration

| Variable | Valeur par défaut | Usage |
| --- | --- | --- |
| `COMPTA_DATA_DIR` | Dossier de données de l’utilisateur | Emplacement de la base, du secret, des sauvegardes et des journaux |
| `COMPTA_DB_PATH` | `compta_pro.sqlite3` dans le dossier de données | Chemin de la base SQLite |
| `COMPTA_LOCAL_BACKUP_DIR` | `backups/` dans le dossier de données | Dossier des sauvegardes locales |
| `COMPTA_BACKUP_INTERVAL_SECONDS` | `86400` | Délai entre sauvegardes automatiques, minimum 60 secondes |
| `COMPTA_SESSION_SECRET` | Fichier local généré | Clé signant les sessions, 32 caractères minimum lorsqu’elle est fournie |
| `COMPTA_HTTPS_ONLY` | `0` | Ajoute l’attribut `Secure` au cookie pour un accès HTTPS local |

Les variables sont lues dans l’environnement du processus. Aucun fichier `.env` n’est lu automatiquement.

## Historique

La page `/backups` affiche les fichiers, leur date, leur taille et leur résultat de vérification. Les échecs locaux et USB apparaissent dans l’historique avec leur message. Sur Linux et macOS, les dossiers et fichiers reçoivent des permissions réservées au compte de l’application. Sous Windows, les fichiers utilisent les permissions ACL du profil utilisateur.
