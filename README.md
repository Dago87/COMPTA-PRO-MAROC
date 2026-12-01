# COMPTA PRO MAROC

A local company-record management app for accounting offices in Morocco. It runs on one computer, stores data in SQLite, and serves a French interface to that computer only. No cloud account or network connection is needed during normal use.

## Current scope

This release manages company records and identifiers (ICE, IF, RC, and TP), lets the user select an active company, and creates and restores local backups. It does not yet handle bookkeeping entries, tax calculations, or declarations.

## Install and start

Windows users can install `COMPTA-PRO-MAROC-Setup.exe`. On macOS, unzip `COMPTA-PRO-MAROC-macos.zip` and move the app to Applications. CI build artifacts are available from the repository's Actions runs; signed and notarized builds require the release signing credentials documented in [the release checklist](docs/release-checklist.md).

On Linux, install Python 3.10 or newer, `pip`, and the `venv` module. Then run:

```bash
python3 launcher.py install
python3 launcher.py run
```

The launcher opens the app in a browser. If port 8000 is occupied, it selects another available local port and prints the address. Stop the server with `Ctrl+C`. Enable or disable startup after login with `python3 launcher.py autostart enable` or `python3 launcher.py autostart disable`.

See [Linux installation](docs/installation-linux.md) for offline installs and [release preparation](docs/release-checklist.md) for building packages.

## Data and security

The database, session secret, backups, and logs live in the current user's application-data directory by default. `COMPTA_DATA_DIR` can set a different data directory; `COMPTA_DB_PATH` can set only the database file. Existing checkout-local data in `database/` is copied into the new location on first start and left in place as a fallback. The database and backups are not encrypted. Read [local security](docs/security.md), [backup system](docs/backup-system.md), and [restore procedure](docs/restore-procedure.md) before using real company information.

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

## Development

```bash
python3 launcher.py install --dev
python3 launcher.py validate
python3 launcher.py build-source
```

The source archive and SHA-256 file are written to `dist/`. To build the current platform's desktop package, install `packaging/build-requirements.txt` and run `python3 launcher.py build-desktop`. Windows builds also require Inno Setup 6.

## License

This project is licensed under [GPL-3.0-or-later](LICENSE).

---

## Français

Logiciel local de gestion des sociétés destiné à un cabinet comptable ou une fiduciaire au Maroc.

### Installation et démarrage

Sous Windows, lancez `COMPTA-PRO-MAROC-Setup.exe`. Sous macOS, décompressez `COMPTA-PRO-MAROC-macos.zip`, puis déplacez l’application dans Applications. Les paquets CI sont disponibles dans les exécutions Actions du dépôt. Les builds signés et notarisés nécessitent les certificats décrits dans la [préparation de diffusion](docs/release-checklist.md).

Sous Linux, Python 3.10 ou une version plus récente est nécessaire avec `pip` et le module `venv` :

```bash
python3 launcher.py install
python3 launcher.py run
```

Le lanceur ouvre l’application dans le navigateur. Si le port 8000 est occupé, il choisit un autre port local disponible et affiche l’adresse. Arrêtez le serveur avec `Ctrl+C`. Pour activer ou désactiver le démarrage automatique après connexion : `python3 launcher.py autostart enable` ou `python3 launcher.py autostart disable`.

### Données et sécurité

La base SQLite, le secret de session, les sauvegardes et les journaux sont enregistrés dans le dossier de données de l’utilisateur. `COMPTA_DATA_DIR` permet de choisir un autre dossier de données et `COMPTA_DB_PATH` de choisir le fichier SQLite. Les anciennes données placées dans `database/` sont copiées au premier démarrage et conservées en secours. La base et les sauvegardes ne sont pas chiffrées. Consultez [Sécurité locale](docs/security.md), [Sauvegardes](docs/backup-system.md) et [Restauration](docs/restore-procedure.md) avant toute utilisation de données réelles.

### Développement

```bash
python3 launcher.py install --dev
python3 launcher.py validate
python3 launcher.py build-source
```

L’archive source et son empreinte SHA-256 sont placées dans `dist/`. Pour construire le paquet de la plateforme en cours, installez `packaging/build-requirements.txt`, puis lancez `python3 launcher.py build-desktop`. Un build Windows requiert aussi Inno Setup 6.
