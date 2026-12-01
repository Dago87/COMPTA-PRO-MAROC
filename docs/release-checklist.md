# Préparation d’une diffusion

## Vérification locale

1. Utilisez un compte système dédié, un dossier de projet appartenant à ce compte et Python 3.10 ou une version plus récente.
2. Installez les dépendances épinglées dans `requirements.lock` avec `scripts/install-linux.sh`. Pour un poste hors ligne, transférez une wheelhouse préparée pour la version de Python et l’architecture cible, puis passez son chemin via `COMPTA_WHEELHOUSE`.
3. Installez les dépendances de test : `.venv/bin/python -m pip install -r requirements-dev.txt`.
4. Lancez `scripts/validate-release.sh`; la diffusion doit attendre si `pip check`, la compilation ou un test échoue.
5. Lancez `scripts/build-source-release.sh` et vérifiez l’empreinte générée avec `sha256sum -c dist/COMPTA-PRO-MAROC-source.tar.gz.sha256`.
6. Installez l’archive dans un dossier propre appartenant au compte comptable. Vérifiez le premier démarrage, la création de la société, l’accès à sa fiche, une sauvegarde locale et la restauration d’une base de test.
7. Configurez et testez le support USB du poste cible avant la mise en service. Une simulation locale de montage ne remplace pas un essai sur le disque et le point de montage réels.

8. Si l’application doit tourner sans lancement manuel après connexion, installez le service utilisateur systemd. Il s’arrête à la déconnexion; les sauvegardes planifiées s’interrompent tant que l’application ne tourne pas.

## Contenu à protéger

Le paquet source est construit à partir d’une liste explicite de fichiers. Il ne doit jamais contenir une base SQLite, un fichier `.session_secret`, un fichier `.env`, une sauvegarde, un mot de passe ou le répertoire `.venv`. Conservez ces données hors du dépôt et gérez-les par utilisateur système. Vérifiez également l’historique Git avant une première publication publique.

## Périmètre et publication

Cette diffusion est destinée à une installation locale sur un seul ordinateur, lancée sur `127.0.0.1`. N’ajoutez pas de reverse proxy public, de tunnel ou de service cloud. La matrice CI vérifie les images Linux Ubuntu, Debian, Fedora et Arch Linux courantes; elle ne garantit pas chaque version de distribution ou architecture. Avant publication, fixez le numéro de version et vérifiez les informations de support et de contact du dépôt. Le script fournit un paquet source local avec une empreinte SHA-256, sans publication automatique.
