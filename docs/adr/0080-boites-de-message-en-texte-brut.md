# ADR 0080 — Boîtes de message en texte brut et textes du kit marqués par le kit

- Statut : **proposé** (audit de main du 2026-12-06, lot C : S1, S2, M2, m10, J6, c5)
- Date : 2026-12-06
- ADR liés : [0069 — Configuration de l'atelier, modules et dossier](0069-configuration-de-l-atelier-modules-et-dossier.md)
  (le paquet `kit`), [0007 — Compatibilité avec les autres ateliers](0007-compatibilite-avec-les-autres-ateliers.md)

## Contexte

Un `QMessageBox` construit à la main garde le format automatique de Qt : un libellé de pièce, un
nom de fichier ou un message venu d'un `.FCStd` comme `<b>…</b>` ou `<img src="file:///…">` y est
lu comme du texte riche. Cinq boîtes appliquaient déjà `setTextFormat(PlainText)` chacune de son
côté, trois l'oubliaient (`near_gap`, `joint_choice`, `existing_file`), et une appelait la fonction
statique `QMessageBox.warning`. Par ailleurs `kit` annonçait n'avoir aucun texte propre à un atelier
tout en embarquant ses libellés sans marque de traduction : l'atelier hôte devait les recopier.

## Décision

1. **Une seule fabrique** : `kit/config/message_box.plain_box(parent, titre, texte, icône)` crée la
   boîte, en texte brut ; l'appelant ajoute ses boutons, l'affiche (`exec` ou `show`) et lit le
   bouton cliqué. `plain_message` (un bouton) s'appuie sur elle. `QMessageBox(` et les fonctions
   statiques (`warning`, `information`…) sont interdits ailleurs : un test AST le vérifie sur
   `freecad/` et `tools/`.
2. **Écrasement** : une boîte d'enregistrement de Qt ne confirme que le nom saisi ; si l'atelier
   y ajoute l'extension (`.csv`, `.pdf`), `features.cutlist_export.completed_target` passe le
   chemin par `free_target` (fenêtre « Le fichier existe déjà » : écraser, « <nom> 2 », annuler).
3. **Textes du kit** : `kit/config/texts.QT_TRANSLATE_NOOP` marque les textes de la page et de
   l'échange dans `page_model` et `import_model` ; `kit.config.TEXTS` les liste. L'atelier ne les
   recopie plus. Le contexte de marquage est celui de la fonction de traduction injectée
   (« Menuiserie ») ; un autre atelier le change dans `texts.py`.
4. **Motifs de refus du fichier des dimensions** (M2) : chaque motif est un gabarit marqué
   (`user_dimensions.REASONS`) ; `TemplatedError` garde le gabarit (`reason_template`) et
   `features.i18n.templated_message` le traduit puis le remplit. Même mécanisme pour les noms
   d'arêtes et de faces cités dans les messages (c5).
5. **Barres d'outils et menu** (J6) : FreeCAD reçoit la chaîne source
   `QT_TRANSLATE_NOOP("Workbench", …)` (convention des ateliers de FreeCAD) ; il la traduit lui-même
   et s'en sert, non traduite, comme clé de l'état enregistré de la barre. Les titres des barres
   gardent leur valeur actuelle (« Menuiserie : Pièces »…) : l'état enregistré n'est pas perdu.

## Conséquences

- Une nouvelle boîte de message passe par `plain_box` ; un test échoue sinon.
- Les fenêtres des tests unitaires qui simulent `PySide` fournissent aussi `QtCore.Qt.TextFormat`.
- Le vocabulaire visible est fixé dans [docs/glossaire.md](../glossaire.md).
