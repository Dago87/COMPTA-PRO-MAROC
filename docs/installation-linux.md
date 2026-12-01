# Linux installation

COMPTA PRO MAROC runs locally and stores its records in SQLite. It requires Linux, Python 3.10 or newer, `pip`, and Python's `venv` module. The first dependency installation needs internet access or a compatible wheelhouse.

The Linux compatibility workflow checks Ubuntu, Debian, Fedora, and Arch Linux images. It does not cover every distribution or processor architecture.

## Install and start

On Debian or Ubuntu, install Python and its virtual environment support:

```bash
sudo apt update
sudo apt install python3 python3-venv python3-pip
```

From the source directory, run:

```bash
python3 launcher.py install
python3 launcher.py run
```

The launcher opens the app in a browser and listens only on `127.0.0.1`. It prefers port 8000 and chooses another available port when needed. Stop the server with `Ctrl+C`.

Set `PYTHON_BIN` to choose another interpreter. For an offline install, set `COMPTA_WHEELHOUSE` to a directory containing compatible wheels:

```bash
PYTHON_BIN=python3.12 python3 launcher.py install
COMPTA_WHEELHOUSE=/path/to/wheelhouse python3 launcher.py install
```

## Data and startup

By default, the database, session secret, backups, and logs are saved under `~/.local/share/compta-pro-maroc/`. Set `COMPTA_DATA_DIR` to choose another data directory or `COMPTA_DB_PATH` to choose only the database file. Existing data in the checkout's `database/` directory is copied to user storage on first start and retained in the original location as a fallback.

Enable or disable automatic startup after login with:

```bash
python3 launcher.py autostart enable
python3 launcher.py autostart disable
python3 launcher.py autostart status
```

The launcher adds or removes a desktop-session startup entry for the current user. Keep the data directory private and do not expose the local service through a proxy or tunnel. See [local security](security.md), [backups](backup-system.md), and [restore procedure](restore-procedure.md).

## Development checks

```bash
python3 launcher.py install --dev
python3 launcher.py validate
```

The launcher uses the versions in `requirements.lock` for runtime dependencies.
