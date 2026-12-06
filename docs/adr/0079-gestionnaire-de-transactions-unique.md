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
   l'application n'a aucune transaction active (`App.getActiveTransaction()`, qui voit aussi une
   transaction de macro encore vide, contrairement à `doc.HasPendingTransaction`, vrai à tort pour
   la transaction implicite d'un script : FreeCAD la valide alors, comme avant) ; `True` / `False` forcent. `own_for(transaction)` traduit le
   paramètre public `transaction: bool = True`.
2. Les fonctions publiques qui ouvraient toujours leur transaction (`make_cut_list`,
   `number_marks`, `make_overall_drawing`, `make_part_drawings`, `make_exploded_drawing`) reçoivent
   `transaction: bool = True`, comme `make_repeat` : `False`, ou une transaction déjà en cours, laisse
   la transaction à l'appelant.
3. Les retours arrière manuels qui relancent l'erreur attrapent `BaseException`, comme le gestionnaire.
4. Côté interface, `run_in_transaction` (panneau Structure) s'appuie sur `refusable_transaction`.

## Conséquences

- Une macro garde sa transaction ; une seule entrée d'annulation pour tout ce qu'elle écrit.
- Une macro qui a ouvert sa transaction (`doc.openTransaction`) est reconnue même avant sa première
  modification ; `transaction=False` reste possible pour la forcer.
- `drawing_transaction` est supprimé (usage interne).
