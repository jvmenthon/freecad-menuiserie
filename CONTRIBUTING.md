# Contribuer

## Environnement de développement

```sh
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pre-commit install
```

Vérifications à lancer avant chaque PR (la CI fait de même) :

```sh
ruff check . && ruff format --check .
mypy freecad tests
pylint freecad tests tools   # code dupliqué uniquement
pytest tests/unit --cov
bandit -c pyproject.toml -r freecad
```

Les tests d'intégration (`tests/integration`) nécessitent FreeCAD ; ils sont ignorés
automatiquement s'il n'est pas importable et tournent dans la CI sur FreeCAD 26.3.
La CI vérifie aussi que l'atelier se charge et s'active dans l'interface de FreeCAD
(`tests/gui/verifier_atelier.py`, mode d'affichage `offscreen`) et joue des scénarios
d'utilisateur au clavier et à la souris avec QTest (`tests/qtest`, voir
[docs/tests-gui-qtest.md](docs/tests-gui-qtest.md)).

## Organisation du code

```
freecad/menuiserie/
├── __init__.py      version et chemins, rien de lourd
├── init_gui.py      enregistrement de l'atelier dans l'interface
├── core/            logique métier pure : aucun import FreeCAD ni Qt
├── features/        objets du document (FeaturePython) : aucun import FreeCADGui ni Qt
├── gui/             commandes, ViewProviders, panneaux de tâche
├── data/            essences et panneaux (JSON)
└── resources/       icônes SVG et traductions
```

Les icônes sont générées par `tools/generer_icones.py` (un dessin par icône), avec le moteur
`tools/icones_svg.py` (volumes projetés en isométrie, style commun) : on modifie le script puis
on relance `python tools/generer_icones.py`. Un test vérifie que les SVG du dépôt correspondent
au script.

## Conception et design patterns

Contrôlé automatiquement par la CI :

- **Code dupliqué** : `pylint` (règle `duplicate-code`, 6 lignes identiques ou plus, hors
  imports, docstrings et signatures). Une duplication se corrige en factorisant (fonction,
  classe de base, fixture pytest), jamais en désactivant la règle.
- **Complexité** : ruff, complexité cyclomatique ≤ 10, au plus 6 arguments (hors `self`),
  12 branches, 6 `return` et 50 instructions par fonction. Au-delà, découper.

Vérifié par l'architecte (dans la spécification) et par le reviewer (dans la revue) :

| Besoin | Pattern attendu | Où |
|---|---|---|
| Objet paramétrique du document | **Proxy** FeaturePython (`execute`, `onChanged`, `dumps`/`loads`) + ViewProvider séparé | `features/`, `gui/view_providers/` |
| Action de l'utilisateur | **Command** FreeCAD (`GetResources`, `IsActive`, `Activated`), une classe par commande | `gui/commands/` |
| Création d'objets | **Fabrique** unique par type (`create_…`), utilisée par les commandes, les scripts et les tests | `api.py`, `features/` |
| Familles interchangeables (assemblages, profils de chant, finitions) | **Strategy** + registre : une classe par variante derrière une interface commune, pas de chaînes de `if type == …` | `core/` |
| Squelette commun de plusieurs objets | **Template Method** (classe de base qui fixe l'ordre, sous-classes qui fournissent les étapes) — seulement si au moins deux variantes existent | `features/` |
| Réaction aux événements du document | **Observer** (`DocumentObserver`, `onChanged`) plutôt que des appels croisés | `gui/` |
| Découpler un proxy de base des règles de haut niveau (ensemble, répétition) | **Observer** : registre de crochets `features/hooks.py` (`PARTS`, `FURNITURE`…) ; les modules `*_hooks` s'y inscrivent, racine de composition `features/__init__.py` (ADR 0081) | `features/` |
| Données métier | objets **valeur** immuables (`dataclass(frozen=True)`), validés à la construction | `core/` |

Règles générales : pas de singleton ni d'état global hors caches explicites et réinitialisables
(exception documentée : les registres de crochets de `features/hooks.py`, écrits une fois à l'import
et réinitialisables par `reset_registries` / `isolated_registries`, ADR 0081) ;
composition plutôt qu'héritage ; dépendances dirigées `gui → features → core`, jamais l'inverse ;
pas de pattern « pour le principe » : un pattern se justifie par au moins deux usages ou un
point d'extension prévu par la feuille de route.

## Entrées utilisateur

Toute valeur saisie (panneau, propriété, script, fichier) peut être nulle, minuscule, énorme
ou transitoire (« 3 » en tapant « 32 »). Elle ne doit jamais figer ni faire planter FreeCAD :

1. **Bornes dans `core/`** : chaque paramètre a un genre borné (`length_param`,
   `count_param`…, 0 = automatique) ; une valeur qui sert de diviseur, de pas ou de
   multiplicateur de nombre est refusée par une `JointError` traduite en dessous d'un minimum
   qui a un sens métier (exemple : pas du perçage ≥ diamètre + 2 mm), jamais acceptée « au
   mieux ».
2. **Pas de boucle sans plafond** : un nombre calculé depuis une saisie (rangs, trous, pièces
   rapportées) est plafonné ; tout plan d'usinage au-delà de `MAX_PLAN_SOLIDS` formes est
   refusé (`JointPlan`), avant toute opération booléenne d'OCC.
3. **Saisie appliquée en fin de frappe** : un champ dont la modification recalcule le document
   est en `setKeyboardTracking(False)` (Entrée, changement de champ ou flèches) ; le direct
   à chaque touche est réservé aux aperçus bon marché. **Exception documentée** : les cotes
   (longueur, largeur, épaisseur) et les surcotes du panneau de la pièce en bois
   (`task_panels/wood_part.py`, `timber_rows.py`) recalculent l'aperçu à chaque frappe, y
   compris les plans d'usinage des assemblages (règle de jv du 2026-10-22, spécification
   `piece-en-bois.md` D2, ADR 0060) ; toute autre exception passe par un ADR.
4. **Erreur expliquée, pas d'exception qui remonte** : un refus devient un message traduit
   (état de l'objet, panneau, rapport), jamais une trace dans une boucle d'événements Qt.
5. **Test** : chaque garde-fou a son test unitaire (valeur 0, valeur juste sous le minimum,
   valeur au minimum).

## Règles FreeCAD

1. **Séparation App / Gui** : un document doit s'ouvrir et se recalculer dans `freecadcmd`.
   Un test vérifie automatiquement les imports de `core/` et `features/`.
2. **FeaturePython** : propriétés groupées avec infobulles, `execute()` déterministe qui ne
   fait que reconstruire `obj.Shape`, sérialisation du proxy par `dumps`/`loads`, propriété
   `Version` et migration dans `onDocumentRestored`. Exception (ADR 0020, étendue par les ADR 0074
   et 0077) : `execute()` peut écrire les valeurs de sortie de son propre objet (`Length`, `Width`,
   `Thickness` et `DrawnBounds`, l'encombrement du dessin, de la pièce en bois à forme libre ;
   `Undone`, la raison d'un assemblage défait),
   déclarées `Output` et en lecture seule, seulement si leur valeur a changé et jamais dans un
   autre objet. Les références `SourceBounds` et `SourceBoundsAxes` ne sont jamais écrites
   pendant un recalcul.
3. **Annuler / rétablir** : chaque commande encadrée par `openTransaction` / `commitTransaction`.
4. **Chargement léger** : imports différés dans `Initialize()`.
5. **Qt** : toujours `from PySide import QtCore, QtGui` (couche de compatibilité FreeCAD),
   jamais `PySide2` ni `PySide6`. Seule exception (ADR 0059) : `tests/qtest/qttest.py`, unique
   point d'entrée de `QtTest`, que la couche `PySide` n'expose pas ; jamais dans `freecad/`.
6. **Traductions** : toute chaîne visible passe par `translate()` ou `QT_TRANSLATE_NOOP` ; le
   vocabulaire est fixé dans [docs/glossaire.md](docs/glossaire.md). Une boîte de message se
   construit par `kit.config.message_box.plain_box` (texte brut), jamais par `QMessageBox(` ni par
   une fonction statique de `QMessageBox` : un test l'impose (ADR 0080).
7. **Unités** : mm en interne, propriétés `App::PropertyLength` pour les cotes.

## Compatibilité avec les autres ateliers

Exigence de jv : l'atelier reste compatible avec les autres ateliers et addons de FreeCAD
(détails : [ADR 0007](docs/adr/0007-compatibilite-avec-les-autres-ateliers.md)).

1. Tout objet géométrique est un `Part::FeaturePython` dont `Shape` est un solide valide,
   enregistré dans le document : utilisable par TechDraw, Assembly, BIM, CAM, `Part::Cut`, STEP,
   et visible sans l'atelier.
2. Aucune modification globale : pas de monkey-patching, pas de préférences hors de
   `Mod/Menuiserie`, pas d'observateur global laissé en place hors d'une opération de l'atelier.
3. Tout est dans notre espace de noms : `freecad.menuiserie`, commandes `Menuiserie_…`, types
   `Menuiserie::…` ; aucun nom qui imite un atelier existant (Woodworking, Assembly…).
4. Aucune dépendance Python à l'exécution hors de FreeCAD et de la bibliothèque standard.
5. Liens paramétriques entre objets par les expressions natives de FreeCAD (`ExpressionEngine`).

## Sécurité

La CI de sécurité lance Bandit, Semgrep (règles communautaires Python, secrets et
GitHub Actions, figées sur un commit), gitleaks, et CodeQL lorsque le dépôt est public.
Pour lancer Semgrep en local :

```sh
pip install semgrep
git clone --depth 1 https://github.com/semgrep/semgrep-rules .semgrep-rules
semgrep scan --metrics=off --error --exclude .semgrep-rules \
  --config .semgrep-rules/python/lang --config .semgrep-rules/generic/secrets
```

Pas de `eval`/`exec`, pas de `pickle`, aucun accès réseau, chemins d'export validés. Les
fichiers de données utilisateur sont lus en JSON uniquement.

## Git

- `main` est protégée : on y entre uniquement par pull request, CI verte et revue validée.
- Une branche par lot : `feat/…`, `fix/…`, `docs/…`, `chore/…`.
- Messages au format [Conventional Commits](https://www.conventionalcommits.org/fr/).
- Versions [SemVer](https://semver.org/lang/fr/) ; la version est la même dans
  `package.xml`, `pyproject.toml` et `freecad/menuiserie/__init__.py` (vérifié par un test).
- Toute évolution notable est ajoutée à `CHANGELOG.md`.

## Agents

Le développement est organisé en cinq rôles (architecte, dev, testeur, sécurité, reviewer),
définis dans [.claude/agents](.claude/agents). Enchaînement d'un lot :

```
Architecte (issue + spec, ADR)  →  Dev (branche + PR)  →  Testeur ∥ Sécurité  →  Reviewer  →  corrections + CI verte  →  merge humain
```

La revue des PR est faite par les agents Claude : testeur et sécurité en parallèle, puis
reviewer (la revue GitHub Copilot, utilisée du 2026-11-23 au 2026-12-03, est retirée). Les
critères communs sont dans [docs/revue/criteres-de-revue.md](docs/revue/criteres-de-revue.md)
et [docs/revue/revue-python-freecad.md](docs/revue/revue-python-freecad.md). Chaque point est
classé bloquant, majeur ou mineur et corrigé ; quand il ne reste que des mineurs, ils peuvent
être reportés dans [docs/corrections-mineures.md](docs/corrections-mineures.md). Une PR n'est prête qu'une fois
la revue corrigée et la CI verte.
