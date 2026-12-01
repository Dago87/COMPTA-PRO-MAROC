# Procédure de restauration

## Restauration depuis l’application

1. Connectez et montez le disque USB si la sauvegarde choisie s’y trouve.
2. Connectez-vous à COMPTA PRO MAROC, puis ouvrez **Sauvegardes**.
3. Vérifiez la date, le nom et le statut `Vérifiée` de la copie à restaurer.
4. Dans la ligne choisie, saisissez exactement `RESTAURER` et validez.
5. L’application contrôle à nouveau la copie, refuse l’action si une opération utilise la base, crée une copie de sécurité locale de l’état courant, puis restaure la base.
6. Le résultat est contrôlé avec `PRAGMA integrity_check`. La page confirme la restauration et indique le nom de la copie de sécurité.

Si une autre requête utilise la base, la restauration est refusée. Réessayez lorsque les opérations en cours sont terminées. Ne débranchez pas le support USB pendant la copie ou la restauration.

## Si l’interface ne démarre pas

Arrêtez le processus Uvicorn. Ne remplacez jamais la base pendant que l’application tourne. Identifiez une copie connue et vérifiez-la en lecture seule :

```bash
python3.13 -c 'import sqlite3,sys; c=sqlite3.connect("file:"+sys.argv[1]+"?mode=ro", uri=True); print(c.execute("PRAGMA integrity_check").fetchone()[0]); c.close()' \
  "/chemin/vers/compta_YYYYMMDDTHHMMSSffffffZ.sqlite3"
```

Le résultat doit être `ok`. Copiez ensuite les fichiers courants `compta_pro.sqlite3`, `compta_pro.sqlite3-wal` et `compta_pro.sqlite3-shm` dans un dossier de secours s’ils existent. Avec Uvicorn arrêté et aucune autre connexion à la base, copiez la sauvegarde vérifiée sous `database/compta_pro.sqlite3`, puis relancez l’application. L’initialisation remet la base en mode WAL. Conservez la copie de l’état précédent jusqu’à la vérification de l’application.

Si `COMPTA_DB_PATH` est configuré, utilisez ce chemin à la place. Cette récupération manuelle est un dépannage hors ligne; privilégiez la restauration intégrée quand l’interface est disponible.
