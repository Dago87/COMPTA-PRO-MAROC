# Installation notes for MX Linux

Follow the general [Linux installation guide](installation-linux.md) for installation, data, and security details.

## Python packages

The app requires Python 3.10 or newer, `pip`, and `venv`. Check the versions available from your configured MX repositories:

```bash
apt-cache policy python3 python3-venv python3-pip
python3 --version
```

If needed, install a maintained Python 3.10+ interpreter without replacing MX Linux's system `python3`, then select it with `PYTHON_BIN` when running `python3 launcher.py install`.

## Start at login

After installation, enable automatic startup for the current desktop session:

```bash
python3 launcher.py autostart enable
```

Disable it with `python3 launcher.py autostart disable`. The same commands work on MX installations that use different init systems.

## USB backups

Mount the drive, open **Sauvegardes**, and enter the absolute path of a folder on the mounted drive. The app checks that the configured location is mounted and writable before copying. See the [backup system](backup-system.md) and [restore procedure](restore-procedure.md).
