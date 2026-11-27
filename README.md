# PrintStudio — v0.1.0

Application de bureau Python pour Windows 10/11, pensée pour l'Epson EcoTank ET-3956 et les autres imprimantes/scanners compatibles avec Windows et NAPS2. Tous les documents sont traités localement. La version de démonstration ne communique avec aucun matériel.

## 1. Installer les prérequis

- Python 3.11 64 bits recommandé (Python 3.10 est également prévu), avec le lanceur Windows `py`.
- GNU Make, comme pour le projet de référence.
- Les pilotes d'impression Epson et Epson Scan 2 : https://www.epson.fr/fr_FR/support/sc/ecotank-et-3956/s/s3330
- NAPS2 récent, version 8.1 ou ultérieure : https://www.naps2.com/download (nécessaire uniquement pour numériser réellement et pour l'OCR).

Connecter l'imprimante par USB ou Wi-Fi et vérifier qu'elle est reconnue dans Windows. Pour une connexion réseau avec TWAIN, configurer le scanner dans Epson Scan 2. Pour eSCL, placer le PC et le scanner sur le même réseau local ; la découverte dépend notamment des réglages réseau et pare-feu. Ne pas désactiver le pare-feu.

Les pilotes et NAPS2 ne sont pas des bibliothèques pip : leur installation est distincte. Aucun exécutable tiers n'est inclus dans cette archive.

## 2. Lancer avec Make

Ouvrir PowerShell ou le terminal de VS Code dans le dossier contenant `Makefile`.

```powershell
make setup PY=3.11
make run
```

Ou directement `make run PY=3.11` : le Makefile prépare automatiquement le venv et installe les dépendances. Pour utiliser Python 3.10, remplacer `PY=3.11` par `PY=3.10`.

| Commande | Fonction |
|---|---|
| `make run` | Ouvrir l'application |
| `make demo` | Ouvrir l'application avec scanner virtuel, sans imprimante physique |
| `make doctor` | Vérifier la présence de NAPS2 et lister les scanners |
| `make test` | Lancer les tests unitaires |
| `make shell` | Ouvrir PowerShell dans le venv |
| `make freeze` | Produire un verrou de dépendances |
| `make clean` | Supprimer le venv sélectionné |

Le Makefile est adapté de https://github.com/Darkzveller/Projet_python_makefile_example/blob/main/Makefile : mêmes variables `PY`, `SRC`, `REQ`, `ARGS`, même emplacement `src/main.py`, même dossier de venv `py3.11` et mémorisation de la version. Les commandes de diagnostic, test et démonstration ont été ajoutées. Il est possible d'utiliser le Makefile d'origine sans modification pour `make run` et `make run ARGS=--demo`.

Sans Make :

```powershell
py -3.11 -m venv py3.11
.\py3.11\Scripts\python.exe -m pip install -r requirements.txt
.\py3.11\Scripts\python.exe src/main.py
```

`requirements.txt` est la liste canonique, `.requirements.txt` est également fourni et renvoie à cette liste (utilisable avec `make run REQ=.requirements.txt`).

## 3. Impression

Déposer les PDF ou cliquer sur Parcourir. Sélectionner un document pour voir ses pages. La plage est propre à chaque fichier (exemple `1-3,5` ; vide = toutes les pages). Cliquer sur Imprimer pour ouvrir le dialogue natif du pilote Windows. Le pilote expose les copies, recto verso, papier, orientation, couleur et ses options avancées (qualité, plusieurs pages par feuille, etc. selon le pilote).

Le logiciel rend les pages PDF dans la surface imprimable avec conservation des proportions (rendu raster, plafonné à 600 DPI pour limiter la mémoire). Les pages sélectionnées sont envoyées en un travail. L'historique confirme l'envoi au système, pas la sortie effective du papier. Les paramètres d'impression standard accessibles via Qt sont mémorisés par imprimante ; les paramètres propriétaires du pilote ne sont pas tous récupérables.

## 4. Numérisation

1. Dans Numériser, choisir la vitre (capot), le chargeur recto ou le chargeur recto verso.
2. Choisir le pilote TWAIN en premier et cliquer sur Détecter les scanners. Essayer WIA ou eSCL si nécessaire.
3. Choisir la résolution, la couleur, le format papier et le format de sortie. Les valeurs DPI sont saisissables, pas obtenues dynamiquement du pilote. Celui-ci peut en refuser certaines. Pour l'ADF duplex, commencer avec A4 et 300 DPI.
4. Sélectionner le dossier et, si souhaité, saisir le nom de fichier.
5. Cliquer sur Numériser / ajouter des pages. Sur la vitre, remplacer la feuille et recommencer pour construire un document multipage ; pour l'ADF, charger la pile selon les limites constructeur. Il est possible de compléter la session avec une autre pile. Une session garde la même résolution pour garantir des exports images cohérents.
6. Vérifier les pages. Les flèches changent l'ordre ; Tourner applique 90° ; Supprimer retire la page sélectionnée. Le détecteur de pages blanches demande une confirmation avant suppression. Nouveau vide la session après confirmation.
7. Cliquer sur Enregistrer et confirmer la destination. Aucun fichier existant n'est écrasé : choisir un autre nom en cas de conflit.

**Formats :** PDF multipage, TIFF multipage, PNG, JPEG, BMP. Les formats image mono-page sont numérotés (`nom_001.png`, etc.) lorsque plusieurs pages existent. Le PDF non OCR préserve les pages du PDF fourni par NAPS2, sans rasterisation supplémentaire par PrintStudio. Les formats image sont rendus à la résolution de la session et le JPEG est recompressé. Des sessions volumineuses à très haute résolution peuvent consommer beaucoup de RAM.

**Redressement :** la case Redresser les pages inclinées utilise le deskew natif de NAPS2 pendant l'acquisition ; elle est indépendante de l'OCR. La rotation de 90° est manuelle dans l'aperçu. Le logiciel ne récupère pas du texte déjà coupé lors du scan.

**OCR (facultatif) :** Réglages > Installer les langues OCR FR + EN (nécessite Internet une fois). Sélectionner PDF et OCR, puis français, anglais ou les deux. L'OCR est effectué à l'export via NAPS2 ; le traitement est local après installation des composants. Il n'est pas utilisé en mode démo.

**Préférences :** les paramètres sont mémorisés indépendamment pour la vitre, l'ADF recto et l'ADF duplex. Dernière source, DPI, couleur, scanner, pilote, papier, format, dossier et corrections sont conservés automatiquement dans `%APPDATA%/PrintStudio/settings.json`. La démo a un dossier distinct. Les fichiers numérisés sont enregistrés uniquement à la demande ; les acquisitions intermédiaires passent par des fichiers temporaires. L'historique local contient des chemins et métadonnées, effaçables depuis l'application. Une session non enregistrée n'est pas récupérable après fermeture.

## 5. Dépannage

- Si NAPS2 n'est pas trouvé : Réglages > Parcourir > `C:\Program Files\NAPS2\NAPS2.Console.exe` > Enregistrer le chemin.
- Si aucun scanner n'est détecté : vérifier Epson Scan 2, essayer TWAIN/WIA/eSCL et exécuter `make doctor`. Le nom exact affiché par NAPS2 peut être saisi manuellement.
- Si le scan bloque : vérifier le papier, les erreurs du scanner et la disponibilité du pilote. Un délai maximal est appliqué à l'appel NAPS2. Il n'y a pas encore d'annulation active dans l'interface.
- Pour vérifier NAPS2 indépendamment :

```powershell
& 'C:\Program Files\NAPS2\NAPS2.Console.exe' --listdevices --driver twain
& 'C:\Program Files\NAPS2\NAPS2.Console.exe' -o 'test.pdf' --noprofile --driver twain --device 'NOM EXACT DU SCANNER' --source glass --dpi 300 --pagesize a4 --bitdepth color --disableocr
```

Référence CLI : https://www.naps2.com/doc/command-line

## 6. Arborescence

```
PrintStudio/
├── Makefile
├── .make-python-version
├── requirements.txt
├── .requirements.txt
├── README.md
├── src/
│   ├── main.py
│   └── printstudio/
│       ├── __init__.py
│       ├── ui.py
│       ├── scanner.py
│       ├── printing.py
│       ├── documents.py
│       └── settings.py
└── tests/
    └── test_core.py
```

## 7. Validation et limites

Tests unitaires exécutés sous Linux : persistance, plage de pages, construction de la commande NAPS2 (simulée), acquisition virtuelle, édition de pages, export PDF/PNG/JPEG/TIFF/BMP, refus d'écrasement, détection de pages blanches. Compilation syntaxique réussie et recettes Make vérifiées en mode `make -n`. L'interface PySide6 n'a pas pu être exécutée dans l'environnement de génération (bibliothèque absente) et Windows, NAPS2 et l'Epson physique ne sont pas disponibles : aucune validation matérielle, ni garantie de toutes les combinaisons DPI/papier/pilote. Faire d'abord `make demo`, puis `make doctor`, puis un test vitre, ADF recto, ADF duplex et impression d'une seule page. Le mode démo ne simule pas le deskew ni l'OCR réel.

Version initiale : pas de contrôle de niveau d'encre, nettoyage des têtes, récupération de session, installateur EXE ni rotation automatique à 90/180°. L'impression s'appuie sur le pilote Windows et ne réimplémente pas un pilote Epson. PyMuPDF, Qt et NAPS2 ont leurs propres licences : les vérifier avant toute redistribution commerciale.
