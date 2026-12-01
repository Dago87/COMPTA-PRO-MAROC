# COMPTA PRO MAROC

A local company-record management application for accounting offices in Morocco. It runs on one computer, stores data in SQLite, and serves a French interface only to that computer. No cloud account or network connection is needed during normal use.

## Current scope

This release manages company records and identifiers (ICE, IF, RC, and TP), lets the user select an active company file, and creates and restores local backups. It does not yet handle bookkeeping entries, tax calculations, or declarations.

## Linux compatibility

The application requires Python 3.10 or newer, `pip`, and Python's `venv` module. The compatibility workflow checks current Ubuntu 24.04, Debian stable, Fedora, and Arch Linux images. Linux distributions and CPU architectures outside that matrix may work, but are not yet verified.

## Quick start

Install Python and its virtual-environment package using your distribution's package manager. On Debian or Ubuntu:

```bash
sudo apt update
sudo apt install python3 python3-venv python3-pip
```

From the project directory, install and start the application as your normal user:

```bash
scripts/install-linux.sh
scripts/run-local.sh
```

Open <http://127.0.0.1:8000> and create the local accounting account's password. The server listens only on the local computer. Stop it with `Ctrl+C`. See [Linux installation](docs/installation-linux.md) for offline installation and optional startup details.

## Data and security

The SQLite database, session secret, and local backups are stored under `database/` by default. Keep these files private and out of public repositories or release archives. The database and backups are not encrypted. Read [local security](docs/security.md), [backup system](docs/backup-system.md), and [restore procedure](docs/restore-procedure.md) before using real company information.

## Documentation

- [Architecture](docs/architecture.md)
- [Linux installation](docs/installation-linux.md)
- [MX Linux notes](docs/installation-mx-linux.md)
- [Security](docs/security.md)
- [Backup system](docs/backup-system.md)
- [Restore procedure](docs/restore-procedure.md)
- [Company records](docs/gestion-des-societes.md)
- [Release checklist](docs/release-checklist.md)
- [Contributing](CONTRIBUTING.md)
- [Security reporting](SECURITY.md)

## Development and source release

Install the development dependencies and run the release checks:

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
scripts/validate-release.sh
scripts/build-source-release.sh
```

The source archive and SHA-256 checksum are written to `dist/`. The archive excludes the local database, session secret, backups, environment files, and virtual environment.

## License

This project is licensed under [GPL-3.0-or-later](LICENSE).

---

## Français

Logiciel local de gestion des sociétés destiné à un cabinet comptable ou une fiduciaire au Maroc.

### Déploiement

- Un ordinateur local et un seul compte comptable.
- Plusieurs dossiers société, protégés par une connexion locale.
- SQLite comme unique stockage applicatif.
- Interface française servie sur `127.0.0.1`; aucun service cloud ni accès réseau n’est requis pendant l’utilisation.

### Fonctions disponibles

- Enregistrement, consultation, activation et désactivation des sociétés.
- Conservation textuelle des identifiants ICE, IF, RC et TP.
- Sélection d’un dossier actif par navigateur local.
- Sauvegardes SQLite locales et copie vérifiée vers un support externe monté.
- Vérification et restauration confirmée des sauvegardes.

Cette version ne gère pas les pièces jointes, les écritures comptables, les déclarations ni les calculs fiscaux.

### Installation rapide sous Linux

Python 3.10 ou une version plus récente doit être disponible, avec `pip` et le module `venv`. Depuis le dossier du projet, lancez :

```bash
scripts/install-linux.sh
scripts/run-local.sh
```

Ouvrez ensuite <http://127.0.0.1:8000>. Lors de la première ouverture, créez le mot de passe du compte comptable. Pour arrêter le serveur, utilisez `Ctrl+C` dans son terminal.

Pour une installation hors ligne, transférez une wheelhouse compatible et lancez l’installation ainsi :

```bash
COMPTA_WHEELHOUSE=/chemin/vers/wheelhouse scripts/install-linux.sh
```

Consultez [Installation Linux](docs/installation-linux.md), [les notes MX Linux](docs/installation-mx-linux.md) et [Sécurité locale](docs/security.md) avant la mise en service.

### Vérifier et construire un paquet source

Dans un environnement qui contient les dépendances de développement :

```bash
scripts/validate-release.sh
scripts/build-source-release.sh
```

Le paquet source et son empreinte SHA-256 sont placés dans `dist/`. Il contient le code, les tests et la documentation, mais exclut la base SQLite, les mots de passe, les secrets de session, les sauvegardes et l’environnement virtuel.

Pour lancer automatiquement l’application avec la session utilisateur sur un système systemd, après l’installation, exécutez `scripts/install-user-service.sh`. Ce service n’ouvre pas de port réseau : il écoute uniquement sur l’ordinateur local. Sur les autres systèmes d’initialisation, utilisez le mécanisme de démarrage local habituel.

La résolution des dépendances utilisée pour la diffusion est épinglée dans `requirements.lock`. Après toute mise à jour de dépendance, mettez à jour le verrou puis relancez les contrôles de diffusion.

### Documentation

- [Architecture](docs/architecture.md)
- [Sécurité](docs/security.md)
- [Sauvegardes](docs/backup-system.md)
- [Restauration](docs/restore-procedure.md)
- [Gestion des sociétés et dossiers](docs/gestion-des-societes.md)
- [Installation Linux](docs/installation-linux.md)
- [Préparation à la diffusion](docs/release-checklist.md)
- [Contribuer](CONTRIBUTING.md)
