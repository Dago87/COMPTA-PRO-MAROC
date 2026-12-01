# Linux installation

COMPTA PRO MAROC runs as a local web application. It does not need a database server or a cloud account. The installer uses a Python virtual environment in the project directory and does not require administrator privileges after Python is installed.

## Requirements

- Linux with Python 3.10 or newer.
- Python's `venv` module and `pip`.
- Internet access for the first dependency installation, or a compatible wheelhouse for offline installation.

The compatibility workflow checks the current Ubuntu, Debian, Fedora, and Arch Linux images. That is a representative test matrix, not a guarantee for every distro release, CPU architecture, or locally modified system.

## Install

Install Python and its virtual-environment package using your distribution's package manager. For example, on Debian or Ubuntu:

```bash
sudo apt update
sudo apt install python3 python3-venv python3-pip
```

Then install and start the application as your normal user:

```bash
scripts/install-linux.sh
scripts/run-local.sh
```

Open <http://127.0.0.1:8000>. On first use, create the password for the local accounting account. Stop the server with `Ctrl+C`.

Set `PYTHON_BIN` if your preferred interpreter is not named `python3`. For example:

```bash
PYTHON_BIN=python3.12 scripts/install-linux.sh
```

For an offline computer, prepare a wheelhouse for the target Python version and CPU architecture, transfer it to the computer, and run:

```bash
COMPTA_WHEELHOUSE=/path/to/wheelhouse scripts/install-linux.sh
```

## Local data and optional startup

By default, the SQLite database, generated session secret, and local backups live under `database/`. Keep that directory in the local account's private storage and out of public archives. The application listens only on `127.0.0.1`; do not expose it through a proxy or tunnel. See [local security](security.md), [backups](backup-system.md), and [restore procedure](restore-procedure.md).

On a system with a systemd user session, the optional service can start the application after you log in:

```bash
scripts/install-user-service.sh
```

The service manager is optional. On other init systems, start the application with `scripts/run-local.sh` or configure the system's usual user-session startup mechanism.

## Development checks

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
scripts/validate-release.sh
```

The installer and runtime use the versions in `requirements.lock`.
