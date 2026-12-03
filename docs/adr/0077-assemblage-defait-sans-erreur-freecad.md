# ADR 0077 — Assemblage défait sans erreur FreeCAD

- Statut : **accepté** (jv, 2026-12-02 : « Défait sans erreur FreeCAD », après « Dans la gui
  c'est suffisamment clair ; pas besoin de la popup FreeCAD »)
- Date : 2026-12-02
- Complète : [ADR 0020](0020-piece-en-bois-enveloppe-d-un-corps.md) (écriture d'une sortie dans
  `execute()`), [ADR 0026](0026-assemblage-defait-par-un-deplacement.md) (assemblage défait par un déplacement),
  [ADR 0074](0074-reparer-les-assemblages.md) (réparer les assemblages)

## Contexte

Un assemblage impossible (pièces qui ne se touchent plus, tenon trop long, pièce supprimée…)
levait une `ValueError` dans `execute()`. Pour FreeCAD, c'est un échec de recalcul : trace Python
et message d'erreur dans la vue rapport, notification d'erreur, objet « Invalid » (croix rouge dans
l'arbre). Or un assemblage défait est un état normal pendant une modification (dessin d'une pièce
en bois modifié, glissement, cote d'ensemble) : l'atelier le signale déjà lui-même (triangle rouge
du panneau Structure, conflits de « Réparer les assemblages », avertissements des panneaux).
L'alerte de FreeCAD fait double emploi et interrompt l'utilisateur à chaque fois.

## Décision

1. **Un assemblage défait est un état de l'atelier.** Quand son plan est impossible (`plan_for`
   lève une `ValueError` traduite), `execute()` retire ses pièces rapportées (forme vide), écrit la
   raison traduite dans sa propriété `Undone` et se termine **sans exception** : ni trace, ni
   erreur, ni notification de FreeCAD. Un assemblage qui tient remet `Undone` à vide.
2. **`Undone`** (`App::PropertyString`, groupe « Assemblage », masquée, en lecture seule, statut
   `Output`) : ajoutée aux nouveaux assemblages et, sans changer `Version`, aux anciens à la
   réouverture. Exception de l'ADR 0020 étendue : `execute()` l'écrit sur son propre objet,
   seulement si sa valeur change ; son écriture ne remet rien à recalculer. Elle est enregistrée :
   un document rouvert montre les assemblages défaits sans recalcul.
3. **Les vraies erreurs restent des erreurs FreeCAD** : `TypeError` (bogue) et pièces qui ne
   correspondent plus à leurs pièces usinées (modification par un script) lèvent comme avant.
4. **Un seul test « cassé »** (`features/joints/feasible`) : `joint_problem` (raison de `Undone`,
   sinon message d'erreur FreeCAD de l'objet « Invalid ») et `object_problem` pour tout objet.
   Ils remplacent les lectures de `State`/`getStatusString` des assemblages : panneau Structure,
   glissement (`drag_joints`), ensembles (`furniture_view`), répétitions (`repeat_joints`),
   aperçu des gabarits (`form_fields`).
5. **Signalement dans l'interface** : l'icône de l'assemblage dans l'arbre de FreeCAD porte le
   triangle rouge de Structure, avec la raison dans l'infobulle de Structure ; la pièce usinée
   garde sa forme précédente (ADR 0026, inchangé).

## Conséquences

- Une pièce supprimée ou qui n'est plus une pièce en bois (lien d'assemblage cassé) rend aussi
  l'assemblage défait (« Assemblage incomplet… ») : c'est une `ValueError` traduite de `plan_for`.
- Après « Annuler », `Undone` peut garder la raison d'avant jusqu'au recalcul suivant, comme
  l'état « Invalid » le faisait.
- La raison est enregistrée dans la langue de la session qui a recalculé ; elle est relue bornée
  et échappée (texte d'un fichier, retouchable à la main), et notée dans le journal de FreeCAD
  (`PrintLog`) quand elle change.

- Plus de fenêtre ni de trace FreeCAD pour un assemblage défait ; `isValid()` est vrai pour un
  assemblage défait : le code et les tests lisent `joint_problem` (ou `api.joint_problem`).
- Le panneau de l'assemblage montre toujours la raison (calcul direct de `plan_for`).
- Un autre addon qui lit `State` ne voit plus ces assemblages en erreur : c'est voulu, ce n'est
  pas une panne de recalcul.
