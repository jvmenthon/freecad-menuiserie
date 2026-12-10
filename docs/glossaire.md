# Glossaire des termes visibles

Termes des textes traduisibles (`QT_TRANSLATE_NOOP`) de l'interface, des messages et de la
documentation. Les identifiants de code et les noms de propriétés restent en anglais et ne
changent pas ; seuls les textes suivent ce glossaire (audit du 2026-12-06, J13).

| Terme | Désigne | Objet | À ne pas écrire |
|-------|---------|-------|-----------------|
| **pièce de bois** | la pièce paramétrique en boîte (planche, tasseau, panneau) | `WoodPart` | « pièce en bois » |
| **pièce en bois** | la pièce dont la forme vient d'un corps ou d'une esquisse FreeCAD (nom choisi par jv, ADR 0020) | `ShapedPart` | « pièce de bois » |
| **pièce** | l'une ou l'autre, quand la différence n'importe pas | `WoodPart` ou `ShapedPart` | |
| **pièce usinée** | la pièce après ses assemblages (ADR 0006) | `MachinedPart` | |
| **ensemble** | le regroupement de pièces qui suit ses cotes (ADR 0008) | `Furniture` | « ouvrage », « meuble » |
| **sous-ensemble** | un ensemble rangé dans un ensemble | `Furniture` imbriqué | |
| **meuble** | seulement au sens du gabarit (« Meuble » : caisson, bureau…) | gabarits | l'objet `Furniture` |
| **caisson** | le gabarit de caisson, ou ses quatre côtés | gabarit `Carcass` | |
| **assemblage** | une jonction entre deux pièces (tenon-mortaise, tourillons…) | `Joint` | « joint » |
| **liste de débit** | la liste des pièces à découper | | « nomenclature » |
| **plan** | une page TechDraw cotée ; « plan de l'ensemble », « plan de pièce » | | « mise en plan » |

Remarques :

- « pièce de bois » et « pièce en bois » sont deux objets distincts (spécification
  `docs/specs/piece-en-bois.md`, ADR 0020) : un texte dit celui dont il parle, ou « pièce » s'il
  vaut pour les deux.
- « ouvrage » ne subsiste que comme intitulé du cartouche des plans (gabarits de page, en français
  fixe) ; les textes de l'interface disent « ensemble ».
- Un test (`tests/unit/test_glossaire.py`) vérifie que les textes traduisibles (`QT_TRANSLATE_NOOP`,
  `translate`, `translated`) n'emploient plus « ouvrage », « meuble », « joint » ni
  « nomenclature » hors des exceptions de ce tableau.
