# PrintStudio — v0.3.0

Application de bureau Python Windows 10/11, compatible en principe avec Epson ET-3956 via le pilote Windows et NAPS2. Ce projet intègre le Makefile Windows, `src/main.py`, `requirements.txt`, `.requirements.txt` et le script Inno Setup. Aucun fichier utilisateur n'est inclus.

## Démarrage

Installer Python 3.11 64 bits avec le lanceur `py`, GNU Make, les pilotes Epson et NAPS2 (version récente). Dans le dossier du projet :

```powershell
make run PY=3.11
make demo
make doctor
make test
```

`make demo` ne communique avec aucun matériel. Les pilotes Epson et NAPS2 restent des dépendances externes, pas des paquets pip. Les paramètres locaux sont dans `%APPDATA%/PrintStudio/settings.json` (démonstration séparée).

## Compilation Windows

Installer Inno Setup si un installateur est souhaité, puis utiliser `make build-single PY=3.11` pour le fichier portable, `make installer PY=3.11` pour le setup, ou `make release PY=3.11` pour les deux. PyInstaller est installé automatiquement par le Makefile. Voir [README_BUILD.md](README_BUILD.md) pour les chemins, prérequis, licences et limites.

## Impression : nouveautés

- Import PDF multiple, glisser-déposer, plages par document, pages paires/impaires, ordre inversé.
- Couleur ou niveaux de gris, recto ou recto verso (bord long/court), copies et assemblage.
- Portrait/paysage, papier A4/A5/A6/A3/B5/Letter/Legal, résolution d'impression ou défaut du pilote.
- 1, 2, 4, 6, 9 ou 16 pages par face, marges en mm, ajustement ou échelle personnalisée, cadre, en-tête et pagination.
- Aperçu de la composition et estimation des feuilles par copie ; PDF de sortie (une copie numérique, indépendamment du recto verso).
- Mémorisation par imprimante ; dialogue Windows facultatif pour les propriétés avancées (type de papier, bac, qualité photo, sans marge, etc. si le pilote les fournit).

Les options listées ne sont pas nécessairement toutes supportées par une imprimante donnée. A3 est proposé pour d'autres imprimantes, pas l'ET-3956. Le recto verso de l'ET-3956 est annoncé pour A4 papier ordinaire. Les marges physiques peuvent couper le contenu si on choisit 0 mm ; les propriétés du pilote peuvent modifier le résultat. L'aperçu affiche la composition logicielle, pas une simulation des marges mécaniques ou du pilote. L'impression rasterise jusqu'à 600 DPI ; un réglage pilote supérieur ne change pas cette limite de rendu. L'export PDF couleur conserve la composition vectorielle quand possible ; l'export gris rasterise à 300 DPI. Les en-têtes sont propres à PrintStudio, pas des métadonnées de pages Web Chrome. Le logiciel ne rend pas les pages Web HTML, ne propose pas leurs arrière-plans CSS, et ne reproduit pas toutes les options de Chrome.

## Numérisation : nouveautés

- Vitre, chargeur recto et chargeur recto verso, résolution choisie par l'utilisateur, format de papier personnalisé (ex. `210x297mm`), couleur/gris/N&B, rotation à l'acquisition et redressement automatique via NAPS2.
- Profil NAPS2 facultatif : cliquer sur « Configurer les profils / options du pilote » pour créer un profil dans NAPS2, puis saisir son nom exact dans PrintStudio. Les options explicites de PrintStudio (pilote, appareil, source, résolution, taille, couleur) remplacent celles du profil ; les autres options dépendent du profil et du pilote. Par exemple : recadrage automatique, balance des blancs, bruit, alignement, compatibilité WIA/TWAIN, compression d'acquisition. Un profil en interface native peut ouvrir le dialogue du fabricant et ne pas respecter tous les réglages imposés. Ne pas activer l'enregistrement automatique du profil pour les scans PrintStudio.
- Ajout de PDF et images existants, réorganisation, rotation, suppression, entrelacement manuel pour scans rectos puis versos, suggestion de pages blanches avec confirmation.
- Retouche de la page sélectionnée (luminosité, contraste, saturation, netteté, recadrage symétrique, rotation fine). La retouche rasterise et remplace la page ; conserver une copie pour les documents importants.
- PDF/PDF OCR, JPEG, PNG, TIFF, BMP ; qualité JPEG, compression TIFF, PDF/TIFF séparés par page, métadonnées titre/auteur. OCR via NAPS2 : installer les langues depuis son interface ou `NAPS2.Console.exe --install ocr-fra` (adapter le code de langue). La commande intégrée installe français et anglais.
- Réglages distincts pour chaque source, dossier mémorisé, ajout de plusieurs pages sur la vitre, choix du fichier de sortie. Le fichier final n'écrase pas silencieusement un scan existant.

Les fonctions avancées restantes (PDF/A, chiffrement, envoi mail, séparation Patch-T, annulation active, OCR automatique des rotations à 90°, profils multiples édités entièrement dans PrintStudio, autosave NAPS2) ne sont pas intégrées à l'interface native ; certaines sont accessibles en ouvrant NAPS2. Les niveaux d'encre et la maintenance dépendent du logiciel Epson. Pas de promesse de compatibilité avec chaque combinaison de pilote, source et DPI.

## Tests

`python -m unittest discover -s tests -v` : 12 tests réussis dans l'environnement de développement. Compilation Python vérifiée. Qt/PySide6 n'est pas installé dans l'environnement de test : interface graphique, Windows spooler, NAPS2 réel et matériel Epson non testés. Les tests du scanner valident la commande construite et les exports via simulation, pas la communication physique. Tester d'abord `make demo` puis `make doctor` et une impression/numérisation d'une page.

Documentation officielle : https://www.naps2.com/doc/command-line ; https://www.naps2.com/doc/profile-settings ; https://www.naps2.com/doc/editing ; https://www.naps2.com/download


## Version 0.3.0 — choix illustrés

- Choix visuels interactifs : couleur/gris, recto, reliure bord long/court, portrait/paysage, pages par face et source scanner. Les dessins et descriptions de reliure changent avec l'orientation. En portrait, bord long = livre ; bord court = bloc-notes. En paysage, l'inverse.
- Le panneau « Plus de paramètres » regroupe la mise en page, les marges, la qualité, l'ordre des pages (ligne/colonne), le format et l'échelle. Le dialogue Windows reste accessible pour les options spécifiques au pilote.
- PDF protégé AES-256 (mot de passe non mémorisé), métadonnées sujet/mots-clés, PDF/A via NAPS2 (pas de chiffrement simultané). La conformité PDF/A n'a pas été vérifiée avec un validateur externe.
- Les profils NAPS2 donnent accès aux réglages spécifiques : recadrage automatique, balance des blancs, réduction du bruit, alignement et compatibilité. La ligne de commande ne permet pas de régler directement toutes ces fonctions. Les réglages du pilote dépendent du matériel.
- Les options Chrome propres aux pages web HTML (arrière-plans CSS, URL de la page web) ne s'appliquent pas aux PDF déjà rendus. L'en-tête PrintStudio et la pagination restent disponibles.
- Tests : 15 tests du moteur (y compris chiffrement, construction PDF/A et ordre des pages). L'interface PySide6 et les périphériques Windows ne sont pas testés dans l'environnement de génération ; essayer `make demo`, puis `make doctor` sur Windows.
- Fonctionnalités NAPS2 non reproduites intégralement dans PrintStudio : annulation active, courriel, sauvegarde automatique par lot, retouche avec recadrage graphique et annulation individuelle. Les fonctions natives restent disponibles dans NAPS2.
