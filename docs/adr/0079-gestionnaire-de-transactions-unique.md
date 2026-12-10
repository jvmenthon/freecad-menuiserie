# ADR 0079 — Un seul gestionnaire de contexte pour les transactions du document

- Statut : **proposé** (audit du 2026-12-06, points F1, F6, J9)
- Date : 2026-12-06
- ADR liés : [0007](0007-compatibilite-avec-les-autres-ateliers.md) (compatibilité, transactions)

## Contexte

Le motif « ouvrir, valider ou abandonner une transaction » était écrit à la main sept fois dans
`features/` et `_api/`, avec des sémantiques différentes : trois copies n'attrapaient que
`Exception` (une `KeyboardInterrupt` ou un `GeneratorExit` laissait la transaction ouverte) ;
seules quelques-unes testaient `HasPendingTransaction`. Or `Document::openTransaction` valide d'office la
transaction en cours : une macro qui appelle `make_cut_list` ou `make_overall_drawing` dans sa
transaction la voyait coupée en deux.

## Décision

1. `features/transactions.py` : `in_transaction(doc, title, *, own=None)`, gestionnaire de contexte
   (patron *Context Manager*). Il ouvre la transaction, la valide à la sortie normale et
   l'abandonne sur toute `BaseException` avant de la relancer ; un échec de l'abandon va dans la
   vue rapport sans masquer l'erreur d'origine. `own=None` ouvre seulement si
   le document n'a pas de transaction en cours (`not doc.HasPendingTransaction`, sémantique
   d'origine de `std_part_watch` et `repeat_empty`) ; `True` / `False` forcent. `own_for(transaction)`
   traduit le paramètre public `transaction: bool = True` : `True` ouvre toujours (comportement
   d'avant l'audit), `False` laisse la transaction à l'appelant.
   Aucune détection automatique de la transaction d'une macro : en `freecadcmd`, FreeCAD ouvre
   d'office une transaction implicite à la première modification d'un script (`UndoMode = 1`),
   indiscernable d'une transaction de macro, que ce soit par `HasPendingTransaction` ou par
   `App.getActiveTransaction()`. Le choix est donc explicite, laissé à l'appelant.
2. Les fonctions publiques qui ouvraient toujours leur transaction (`make_cut_list`,
   `number_marks`, `make_overall_drawing`, `make_part_drawings`, `make_exploded_drawing`) reçoivent
   `transaction: bool = True`, comme `make_repeat` : `True` ouvre la transaction de la fonction,
   `False` laisse la transaction à l'appelant (rien n'est ouvert, validé ni abandonné).
3. Les retours arrière manuels qui relancent l'erreur attrapent `BaseException`, comme le gestionnaire.
4. Côté interface, `run_in_transaction` (panneau Structure) s'appuie sur `refusable_transaction`.

## Conséquences

- Une macro qui veut une seule entrée d'annulation pour tout ce qu'elle écrit ouvre sa transaction
  et passe `transaction=False` aux fonctions publiques ; sans cela, comme avant l'audit, la
  fonction ouvre la sienne (FreeCAD valide alors celle de la macro).
- Aucune détection implicite : un script qui a seulement modifié le document garde le comportement
  de `main` (une entrée d'annulation par fonction).
- `drawing_transaction` est supprimé (usage interne).
