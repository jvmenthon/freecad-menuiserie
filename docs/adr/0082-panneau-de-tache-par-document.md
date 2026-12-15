# ADR 0082 — Un panneau de tâche par document avec FreeCAD 26.3

- Statut : **accepté** (jv, 2026-12-09 : « Ok pour l'adr 82 » ; révisé le 2026-12-10 sur son
  choix « Panneau par document dans #304 », la première version gardait un seul panneau à la fois)
- Date : 2026-12-07, révisé le 2026-12-10
- ADR liés : [0023](0023-freecad-1-1-minimum.md), [0084](0084-freecad-26-3-minimum.md) (version minimale), [0046](0046-arbre-simplifie-mode-simple.md)
  (tâche en cours)

## Contexte

FreeCAD 26.3 permet d'éditer plusieurs documents en même temps (source 26.3) :

- chaque document a son panneau de tâche : `Gui.Control.activeDialog()`, `closeDialog()`,
  `showDialog()` et `activeTaskDialog()` prennent un document de l'interface en argument
  facultatif et, sans lui, agissent sur le **document actif** (`Gui/Control.cpp`, `docOrDefault`) ;
- chaque document réserve sa transaction : `doc.openTransaction()` la réserve dans `doc`
  lui-même (`Document::openTransaction`, malgré la docstring Python qui parle du document actif),
  mais `App.getActiveTransaction()` ne rend que celle du document actif
  (`getBookedTransactionID`) ; `App.closeActiveTransaction(abort, id)` solde l'identifiant dans
  tous les documents qui l'ont réservé (`App/AutoTransaction.cpp`).

Jusqu'à 1.1, un seul panneau et une seule transaction existaient pour toute l'application.

La première version de cet ADR gardait sous 26.3 la règle de 1.1 (un seul panneau, commandes
grisées dans tous les documents). jv a jugé cela contraire à 26.3 et a choisi un panneau par
document (2026-12-10).

## Décision

1. **Sous FreeCAD 26.3, un panneau par document**, comme FreeCAD. Une commande de l'atelier n'est
   grisée que si un panneau (de l'atelier ou d'un autre atelier) est ouvert dans le **document
   actif**. Quitter un document laisse son panneau ouvert ; FreeCAD l'affiche de nouveau au
   retour.
2. **Chaque panneau travaille dans son document** : il s'y affiche, s'y ferme, y lit sa boîte de
   tâche, et sa transaction y est lue par son identifiant (`booked_transaction(doc)`, qui lit
   `doc.getBookedTransactionID()`), jamais par `App.getActiveTransaction()`, puis soldée par
   `App.closeActiveTransaction(abort, id)`, quel que soit le document actif (rappels différés
   compris). Les commandes et observateurs qui visent un document (réparation des assemblages,
   glissement, Structure) lisent aussi panneau et transaction dans ce document.
3. **Registre des panneaux de l'atelier par document** (`task_panels/active.py`, une clé par
   document) : « Structure » et l'affichage temporaire
   interrogent le panneau du document actif.
4. Tout passe par `gui/task_control.py` (module sans état, réutilisable) : `dialog_open(doc)`,
   `show_dialog`, `close_dialog`, `active_task_dialog`, `transaction_open`,
   `booked_transaction`, `panel_key`. Depuis l'ADR 0084 (FreeCAD 26.3 minimum, 2026-12-10), ce
   module ne garde plus de branche pour FreeCAD 1.1 (un panneau et une transaction pour
   l'application).

## Conséquences

- Sous 26.3, on peut créer une pièce dans un document pendant qu'un panneau reste ouvert dans
  un autre : chacun garde sa transaction et son entrée d'annulation (scénario QTest
  `scenario_document_ferme`).
- Un document fermé emporte son panneau : `close_dialog` ne fait alors rien (le panneau du
  document actif n'est pas le sien) ; `show_dialog` refuse un document sans interface.
- Les observateurs de sélection des panneaux filtrent déjà par document.
- Les scripts de vérification mono-document (`tests/gui/`, `tools/captures_interface.py`)
  gardent `Gui.Control` sans argument : avec un seul document ouvert, c'est le même panneau.
- FreeCAD 26.3 n'importe à la réouverture d'un fichier que les modules de proxy déjà chargés ou
  situés dans un dossier de modules de FreeCAD (`Mod/`, extensions) : l'atelier s'installe donc
  dans `Mod/` ou par le gestionnaire d'extensions (README).
- Un panneau construit pendant que son document n'est pas actif ne connaît pas le nom de sa
  transaction : la pose sans entrée d'annulation de l'ouverture (`_without_transaction`) n'est
  alors pas faite (une entrée « vide » peut rester après « OK » sans changement).
- `unsetEdit` d'un objet déjà détruit ne ferme rien (le panneau est parti avec son
  document).
- Limite : l'affichage temporaire (transparence, teinte, `display_io`) juge la transaction du
  document actif ; un style posé sur un objet d'un autre document que l'actif serait traité
  comme hors panneau (retiré plus tard, sans entrée d'annulation). Aucune commande de l'atelier
  ne le fait aujourd'hui.
- Limite : une tâche d'un document qui modifierait des objets liés depuis un autre document
  ouvert (liens entre documents) n'est pas protégée contre un panneau ouvert dans cet autre
  document ; l'atelier ne crée pas de tels liens.
