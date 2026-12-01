# Installation notes for MX Linux

Follow the general [Linux installation guide](installation-linux.md) for the full installation, data, and security instructions. These notes cover MX Linux-specific points.

## Python packages

The installer requires Python 3.10 or newer, `pip`, and `venv`. Check what your configured MX repositories provide:

```bash
apt-cache policy python3 python3-venv python3-pip
python3 --version
```

If the repository version meets the requirement, install the packages:

```bash
sudo apt update
sudo apt install python3 python3-venv python3-pip
```

If it does not, install a maintained Python 3.10+ interpreter without replacing MX Linux's system `python3`. Select it with `PYTHON_BIN` when running `scripts/install-linux.sh`.

## Start at user login

After installing, you can use the optional systemd user service:

```bash
scripts/install-user-service.sh
```

The service starts after the user logs in and stops when that session ends. Check it with `systemctl --user status compta-pro-maroc.service`. To remove it, run `systemctl --user disable --now compta-pro-maroc.service`, delete `~/.config/systemd/user/compta-pro-maroc.service`, then run `systemctl --user daemon-reload`.

Some MX Linux installations use sysvinit or do not have a systemd user manager. In that case, launch with `scripts/run-local.sh` or use the local session startup mechanism you prefer.

## USB backups

Mount the drive in MX Linux, open **Sauvegardes**, and enter the absolute path of a folder on the mount point. The application refuses the copy if the path is not mounted or is not writable. See the [backup system](backup-system.md) and [restore procedure](restore-procedure.md).
