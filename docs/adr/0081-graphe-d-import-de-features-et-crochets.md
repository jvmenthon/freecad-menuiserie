# ADR 0081 — Graphe d'import de `features/` acyclique et registre de crochets

- Statut : **proposé** (audit du 2026-12-06, points F2, F3, F10 ; mineurs p3, p4 ; revue de la PR #303 : R2, m7)
- Date : 2026-12-06
- ADR liés : [0007](0007-compatibilite-avec-les-autres-ateliers.md) (pas d'observateur dans `features/`), [0078](0078-repetition-vide-supprimee.md)

## Contexte

Trente imports différés (dans le corps d'une fonction) entre modules de `features/` contournaient des
cycles : les proxys de base (`WoodPart`, `ShapedPart`, `Distance`, `JointFeature`) importaient à
l'intérieur de leurs méthodes les règles d'ensemble et de répétition qui, elles, dépendent des
proxys. Le graphe n'était pas un DAG : remonter un import en tête de fichier cassait au
chargement, et `pylint` ne voyait pas les dépendances réelles.

## Décision

1. **Registre de crochets** (`features/hooks.py`, patron *Observer* / inversion de dépendance) :
   `ProxyHooks` regroupe, par type d'objet (`PARTS`, `SHAPED_PARTS`, `FURNITURE`, `REPEATS`,
   `DISTANCES`, `JOINTS`), les crochets `restored`, `changed`, `executed`, `removed` et `released`.
   Un crochet sans inscrit ne fait rien ; `priority` ordonne les inscrits. Le module n'importe que
   `freecad_types` et `i18n` (journal).
2. **Les inscriptions se font à l'import de `features/`**, pas à l'initialisation de l'interface :
   `features/__init__.py` importe `furniture_hooks`, `repeat_hooks`, `machined_hooks` et
   `shaped_hooks` quand FreeCAD est disponible. Un document se restaure ainsi dans `freecadcmd` sans
   interface, avant tout objet. `features/__init__.py` est la seule racine de composition : aucun
   autre module n'importe un `*_hooks`.
3. **Descendre les prédicats de bas niveau** quand un simple prédicat suffit : `repeat_kind.py`
   (`is_repeat`, `is_copy`, par l'identifiant de type figé de l'ADR 0043), `joints/touch.py`
   (`touch_framed_joints`), `picked_furniture.py` (`furniture_candidate`).
4. **Factorisation** (F3) : `MaterialProxy` porte `onChanged` (membre d'ensemble, via
   `MEMBER_TRIGGERS`), `unsetupObject` et `finish_restore` ; les aides de matériau de la
   restauration vivent dans `wood_material_restore.py` (p3).
5. **Garde-fou** : `tests/unit/test_graphe_features.py` (analyse AST) exige un graphe d'imports de
   tête acyclique et interdit tout import différé entre modules de `features/`, sauf la liste
   blanche `DEFERRED_ALLOWED` de ce test (chaque entrée porte sa raison ; vide à l'écriture de
   cet ADR). Les imports de `FreeCAD`, `TechDraw` et autres modules externes différés ne sont pas
   concernés.

6. **Exception documentée à « pas d'état global » (CONTRIBUTING).** `PARTS`, `FURNITURE`, etc. sont
   des instances de module : un registre par type d'objet est le point d'extension voulu (au moins
   deux inscrits par crochet, vérifié par `test_le_paquet_inscrit_les_regles_dans_chaque_crochet`).
   Ils sont écrits une seule fois, à l'import de `features/` (racine de composition), puis seulement
   lus : ce ne sont pas les observateurs globaux permanents que l'ADR 0007 § 3 interdit dans `App`
   / `Gui` (rien n'y est branché sur le document, le proxy appelle simplement ses crochets).
   Pour les tests : `hooks.reset_registries()` vide les registres et `hooks.isolated_registries()`
   (gestionnaire de contexte) sauvegarde puis rend les inscrits.
7. **Restauration tolérante** (revue de la PR #303, sécurité m7) : les crochets `restored` sont
   *isolés* (`Hook(isolated=True)`) : un inscrit qui lève (`Exception`) n'empêche pas les suivants
   (ni `make_label_unique`) et l'erreur est consignée dans la vue rapport ; les autres crochets
   laissent remonter la première exception, comme l'enchaînement d'appels d'avant.

## Conséquences

- Les dépendances réelles sont visibles en tête de fichier et vérifiées par `pylint`.
- Une règle de haut niveau s'ajoute en s'inscrivant, sans toucher au proxy de base.
- Contrainte : l'ordre des règles à la suppression d'une pièce (copies de répétition d'abord, puis
  voisines d'ensemble) tient à `priority`, non plus à l'ordre des appels ; `BEFORE_FURNITURE` le
  documente.
- Un test qui simule FreeCAD (`sys.modules["FreeCAD"]`) importe aussi les modules d'inscription :
  il doit simuler `Part`.
