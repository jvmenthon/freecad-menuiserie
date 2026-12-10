# ADR 0084 — FreeCAD 26.3 minimum

- Statut : **accepté** (demande de jv le 2026-12-10 : « la version minimal est maintenant la 26.3 »)
- Date : 2026-12-10
- ADR liés : [0023 — FreeCAD 1.1 minimum](0023-freecad-1-1-minimum.md) (remplacé),
  [0082 — Un panneau de tâche par document](0082-panneau-de-tache-par-document.md)

## Contexte

FreeCAD 26.3 est sorti le 2026-12-03. La PR #304 a rendu l'atelier compatible (ADR 0082 : un
panneau de tâche et une transaction par document) en gardant FreeCAD 1.1 : la CI testait les deux
versions et `gui/task_control.py` choisissait son comportement d'après `App.Version()`. jv passe
la version minimale à 26.3.

## Décision

1. La version minimale de FreeCAD est **26.3** (`<freecadmin>26.3.0</freecadmin>` dans
   `package.xml`) ; le gestionnaire d'extensions ne propose plus l'atelier aux versions
   antérieures.
2. La CI d'intégration, de chargement dans l'interface, des scénarios QTest et des captures ne
   tourne plus que sur FreeCAD 26.3.
3. Le code propre à FreeCAD 1.1 est retiré : `gui/task_control.py` n'a plus de test de version
   (`per_document_dialogs` supprimé) ; le registre des panneaux est toujours indexé par document ;
   le scénario QTest `scenario_document_ferme` ne garde que le cas « un panneau par document ».
4. Python ≥ 3.10 et les replis Qt 5 / Qt 6 sont **inchangés** : ils ne coûtent rien et
   l'atelier ne lit pas la version de Qt avec laquelle FreeCAD est construit.

## Conséquences

- Une CI plus courte (un job d'intégration au lieu de deux).
- Les commentaires qui décrivent un comportement vérifié sous FreeCAD 1.1 (annulation des
  propriétés dynamiques, nommage topologique, origines…) sont gardés : ils disent ce qui a été
  vérifié et à quelle version ; les tests d'intégration correspondants tournent désormais sous 26.3.
- Les ADR, le journal des modifications, les spécifications, les recettes et les vérifications
  d'interface antérieurs gardent leurs mentions de la 1.0 et de la 1.1 : ils décrivent ce qui
  était vérifié à leur date.
- `tests/unit/test_version_minimale.py` vérifie que `package.xml` et la CI restent d'accord sur
  la version minimale.
- Un utilisateur sur FreeCAD 1.1 doit passer à la 26.3.
