# Compiler PrintStudio sous Windows

Les fichiers `Makefile`, `installer.iss` et `.gitignore` sont déjà intégrés à la racine du projet complet. Le Makefile conserve les commandes existantes.

- `make build PY=3.11` : `dist/PrintStudio/PrintStudio.exe` (conserver tout le dossier).
- `make build-single PY=3.11` : `dist/PrintStudio_Portable.exe` (un seul fichier).
- `make installer PY=3.11` : compile le mode dossier puis Inno Setup et produit `release/PrintStudio_Setup.exe`.
- `make release PY=3.11` : génère les deux distributions.
- `make clean-build` : supprime uniquement les sorties de compilation et les deux fichiers spec générés.

PyInstaller est installé automatiquement dans le venv pour les commandes de compilation uniquement. Installer Inno Setup séparément depuis https://jrsoftware.org/isdl.php. Le Makefile utilise par défaut Inno Setup 6. Pour un autre emplacement, fournir par exemple `make installer "ISCC=C:/Program Files (x86)/Inno Setup 7/ISCC.exe"`. Si ISCC.exe est accessible dans PATH : `make installer ISCC=ISCC.exe`.

Le setup installe PrintStudio pour l'utilisateur courant, sans demander de droits administrateur, et propose un raccourci Bureau. Les préférences dans %APPDATA%/PrintStudio sont conservées lors de la désinstallation. NAPS2 et les pilotes Epson ne sont ni intégrés ni installés automatiquement. NAPS2 peut être téléchargé depuis https://www.naps2.com/download ; son chemin peut être renseigné dans PrintStudio.

## Publication GitHub et licences

Ce patch ne redistribue pas NAPS2 et ne contient aucun binaire. Ne pas ajouter les venv, build, dist ou release au dépôt. Avant de publier des exécutables, vérifier les licences exactes des dépendances installées, conserver les avis et textes de licences applicables, fournir les sources correspondantes et les scripts de construction selon les obligations applicables. PyMuPDF est AGPL-3.0 ou commercial ; PySide6 est notamment disponible sous LGPLv3/GPLv3. Le mode dossier est préférable pour faciliter le remplacement des bibliothèques Qt sous LGPL. Un simple lien vers un dépôt ne constitue pas nécessairement l'ensemble des éléments requis. Aucun choix de licence n'a été effectué à la place de l'auteur.

Validation : lecture statique et simulation des commandes GNU Make (`make -n`), pas de compilation Windows ni de test de l'installateur. Les exécutables sont non signés par défaut.
