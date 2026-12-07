# ADR 0082 — Un seul panneau de tâche à la fois, même avec FreeCAD 26.3

- Statut : **proposé** (compatibilité FreeCAD 26.3, demande de jv du 2026-12-07)
- Date : 2026-12-07
- ADR liés : [0023](0023-freecad-1-1-minimum.md) (version minimale), [0046](0046-arbre-simplifie-mode-simple.md)
  (tâche en cours)

## Contexte

FreeCAD 26.3 permet d'éditer plusieurs documents en même temps : chaque document a son propre
panneau de tâche. `Gui.Control.activeDialog()`, `closeDialog()`, `showDialog()` et
`activeTaskDialog()` prennent un document de l'interface en argument facultatif et, sans lui,
agissent sur le **document actif** (source 26.3, `Gui/Control.cpp`, `docOrDefault`). Jusqu'à
1.1, un seul panneau existait pour toute l'application et ces fonctions ne prenaient pas
d'argument.

Conséquences constatées en CI sous 26.3 (scénario QTest `scenario_document_ferme`) : un panneau de
l'atelier ouvert dans le document A n'est plus vu depuis le document B, les commandes de
l'atelier y redeviennent actives (un second panneau, une seconde transaction pourraient s'ouvrir),
et un `closeDialog()` lancé quand B est actif fermerait le panneau de B, pas celui de A.

## Décision

1. L'atelier garde la règle de 1.1 : **un seul panneau de tâche à la fois**, tous documents
   confondus. Une commande de l'atelier est grisée si un panneau (de l'atelier ou d'un autre
   atelier) est ouvert dans n'importe quel document.
2. Un panneau s'affiche, se ferme et lit sa boîte de tâche **dans son propre document**.
3. Tout passe par `gui/task_control.py` (module sans état, réutilisable) : `dialog_open`,
   `show_dialog`, `close_dialog`, `active_task_dialog`. La version est lue une fois par appel
   (`App.Version()`, majeure ≥ 26) : sous 1.1, les appels restent ceux d'avant, sans argument.
   Plus aucun appel direct à `Gui.Control` dans `freecad/`.

## Conséquences

- Même comportement qu'en 1.1. Sous 26.3, revenir au document du panneau le fait réapparaître
  (FreeCAD) ; le panneau reste le seul ouvert.
- Les transactions et le registre de la tâche en cours (`task_panels/active.py`) restent
  uniques : rien à changer.
- Autoriser un panneau par document (vraie édition multi-documents) reste possible plus tard,
  dans un ADR à part : transactions et registre par document.
