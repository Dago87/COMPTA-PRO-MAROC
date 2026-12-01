# Restore procedure

## Restore from the application

1. Connect and mount the USB drive if the selected backup is stored there.
2. Sign in to COMPTA PRO MAROC and open **Sauvegardes**.
3. Check the backup date, filename, and `Vérifiée` status.
4. In the selected row, enter exactly `RESTAURER` and confirm.
5. The application checks the backup again, refuses the restore if another database operation is active, saves the current database as a safety copy, and restores the selected file.
6. The application runs SQLite's integrity check and confirms the restore with the name of the safety copy.

If another request is using the database, the restore is refused. Retry after the current operation finishes. Do not disconnect the USB drive during copying or restoration.

## If the application will not start

Stop COMPTA PRO MAROC first. The default data directory is `%LOCALAPPDATA%\COMPTA PRO MAROC` on Windows, `~/Library/Application Support/COMPTA PRO MAROC` on macOS, and `~/.local/share/compta-pro-maroc` on Linux. `COMPTA_DATA_DIR` may set a different location; `COMPTA_DB_PATH` may set a different database file.

On Linux or macOS, use Python to check a backup without changing it:

```bash
python -c 'import pathlib,sqlite3,sys; p=pathlib.Path(sys.argv[1]).resolve(); c=sqlite3.connect(p.as_uri()+"?mode=ro",uri=True); print(c.execute("PRAGMA integrity_check").fetchone()[0]); c.close()' \
  "/path/to/compta_YYYYMMDDTHHMMSSffffffZ.sqlite3"
```

In Windows PowerShell, use the same check with a Windows path:

```powershell
python -c "import pathlib,sqlite3,sys; p=pathlib.Path(sys.argv[1]).resolve(); c=sqlite3.connect(p.as_uri()+'?mode=ro',uri=True); print(c.execute('PRAGMA integrity_check').fetchone()[0]); c.close()" "C:\Users\You\AppData\Local\COMPTA PRO MAROC\backups\compta_YYYYMMDDTHHMMSSffffffZ.sqlite3"
```

The result must be `ok`. Copy the current database and any adjacent `-wal` or `-shm` files to a separate recovery folder before replacing anything. With the application stopped, copy the verified backup to the database path, keeping the configured filename. Windows users can make these copies in File Explorer; macOS and Linux users can use their file manager or command line. Restart the application and confirm the company records are present. Keep the saved pre-restore files until the recovered database has been checked.

After an application update, the previous checkout-local database is retained in the old `database/` folder as a fallback. Do not delete it until the new installation and its backups have been checked.
