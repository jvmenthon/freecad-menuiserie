# Plans cotés imprimables (atelier et client)

- Statut : **validée par jv** (2026-11-12, réponses en § 6 ; « go maintenant »)
- Issue : #153 (étude de marché du 2026-11-04, sous-issue de la revue UX #217)
- ADR : [0053](../adr/0053-plans-cotes-avec-techdraw.md)
- Demande : plan de l'ensemble coté (vues, cotes principales) en PDF pour l'atelier ; vue 3D soignée
  pour le client et le devis ; plan par pièce avec ses usinages. Piste : TechDraw, sans modifier
  FreeCAD globalement (ADR 0007). Besoin à valider en entretiens : on vise donc un premier lot
  petit et utile seul.

## 1. Trois livrables

| Livrable | Public | Contenu |
|---|---|---|
| **Plan de l'ensemble** | atelier | une page : face, coupe verticale A-A, coupe horizontale B-B, perspective filaire, cotes hors tout (L × l × H), cartouche (nom, matériau, échelle, date) ; choix de jv du 2026-11-13 au lieu de « face, dessus, côté » |
| **Vue client** | client, devis | une page : vue 3D ombrée avec textures, fond blanc, cotes hors tout, sans traits cachés |
| **Plan de pièce** | atelier | une page par pièce : vues utiles, cotes de la pièce, cotes des usinages (tenons, mortaises, rainures, perçages), repère, matériau, quantité |
| **Vue éclatée** | atelier, client | une page : perspective de l'ouvrage dont chaque pièce s'écarte du centre (demande de jv du 2026-11-13) |

Les trois s'obtiennent depuis la sélection (un ensemble, ou des pièces) ; sans sélection, tout le
document.

## 2. Principe (ADR 0053)

- **Pages TechDraw standard** (`TechDraw::DrawPage`, `DrawViewPart`, `DrawViewDimension`),
  construites par une commande, à la demande, à partir des formes de l'atelier (ADR 0007 : ce sont
  des `Part::Feature` ordinaires, TechDraw les lit sans l'atelier). Aucun nouveau type d'objet.
- **Gabarit de page** : les gabarits de l'atelier (A4 à A0, paysage et portrait, cartouche en
  français) livrés dans son dossier `resources/templates/` ; à défaut, un gabarit ISO de TechDraw.
  Rien n'est installé ni modifié dans FreeCAD (amendement du 2026-11-13).
- **Régénération** : les pages produites portent une propriété masquée `MenuiserieDrawing` ; la
  commande les retrouve et les reconstruit (comme la liste de débit, ADR 0013). Une page modifiée à
  la main par jv n'est jamais écrasée sans le dire : la commande propose une nouvelle page.
- **PDF** : export par TechDraw (`TechDrawGui.exportPageAsPdf`), bouton « Exporter en PDF » dans le
  panneau de la commande ; le PDF multi-pages des plans de pièce réutilise le mécanisme du PDF de la
  liste de débit.
- **Vue client** : TechDraw n'ombre pas ni ne texture les faces. La vue client est donc une capture
  de la vue 3D de FreeCAD (arrière-plan blanc, vue isométrique, textures de l'atelier), insérée dans
  une page par `TechDraw::DrawViewImage`, avec à côté d'une vue filaire TechDraw vectorielle (§ 6, réponse 3).

## 3. Cotes

- **Hors tout** : trois cotes (longueur, largeur, hauteur) lues sur l'enveloppe exacte de
  l'ensemble (ADR 0049), jamais sur la boîte englobante d'un déplacement en cours.
- **Pièce** : longueur, largeur, épaisseur, plus les usinages lus dans les enregistrements des
  assemblages (ADR 0003, 0006) : position de la mortaise depuis le chant, section et longueur du
  tenon, profondeur, diamètre des perçages. Le calcul est pur (`core/drawing/`), la création des
  cotes TechDraw est dans `features/drawing_*.py` (même découpage que la liste de débit).
- Les cotes sont des **cotes TechDraw rattachées à la géométrie de la vue** : elles suivent un
  changement de forme à la régénération. Le risque (références d'arêtes qui se renumérotent) est
  levé par un lot de preuve de faisabilité (§ 5, lot P-a) avant tout le reste.

## 4. Hors périmètre

- Nomenclature, étiquettes de pièces, plan de coupe des panneaux : voir la liste de débit.
- Export DXF/DWG, mise en plan automatique d'ouvrages à biais complexes (une vue de face
  supplémentaire sur l'axe de la pièce, plus tard).
- Aucune préférence ni gabarit global de TechDraw modifiés.

## 5. Découpage

| Lot | Contenu | CI |
|---|---|---|
| P-a | preuve de faisabilité : page + 3 vues + cotes hors tout sur un meuble de test, régénération, export PDF (tests d'intégration FreeCAD) | oui |
| P-b | plan de l'ensemble : commande, panneau (format, échelle, orientation des vues), cartouche | oui |
| P-c | plan de pièce avec usinages ; vue éclatée (ajoutée le 2026-11-13) ; PDF multi-pages reporté | oui |
| P-d | vue client (capture ombrée + page) | oui |
| P-e | icônes, infobulle avec prérequis (ADR 0052), traductions, documentation | oui |

**PR #247** : lots P-a, P-b et P-c avec la vue éclatée. P-d (vue client) et P-e (traductions,
documentation) sont **reportés** à une PR suivante ; icônes et infobulles des commandes sont déjà
faites.

Un seul jalon, une PR vers `master` à la fin, revue complète (testeur, sécurité, reviewer) sur
cette PR.

## 6. Réponses de jv (2026-11-12)

1. **Premier lot** : pas de réponse ; recommandation appliquée, le plan de l'ensemble d'abord.
2. **Format de page** : A3 paysage par défaut, **réglable dans la configuration de l'atelier**
   (ADR 0031 : réglages `DrawingPageFormat` et `DrawingPageOrientation`), et modifiable dans le
   panneau pour un plan donné.
3. **Vue client** : **les deux par défaut** (capture ombrée de la vue 3D en image *et* vue filaire
   TechDraw vectorielle sur la même page), **réglable** dans la configuration (`DrawingClientView` :
   les deux, image seule, filaire seule).
4. **Plans de pièce** : pas de réponse ; recommandation appliquée, une page par pièce distincte,
   quantité au cartouche.
5. **Page modifiée à la main** : pas de réponse ; recommandation appliquée, jamais écrasée.
6. **Cartouche** : ouvrage, matériau, échelle, date, auteur, plus **client** et **numéro de devis**,
   tous deux **facultatifs** (laissés vides, ils n'apparaissent pas).
7. **Entretiens** : « go maintenant », les usinages par pièce (P-c) se font dans la foulée.

Les réglages de plan s'ajoutent au catalogue de la configuration de l'atelier (ADR 0031, issue
#148). Tant que la page de préférences n'existe pas, ils sont lus dans les paramètres de l'atelier
(`Mod/Menuiserie`) avec leurs valeurs par défaut.

## 7. Réalisation

- **P-a** (fait) : `features/drawing.py`, `core/drawing/` ; tests `tests/integration/test_plan_ouvrage.py`.
  Les cotes hors tout sont des `TechDraw::DrawViewDimExtent` (`TechDraw.makeExtentDim`) sur toute
  la vue de face (largeur, hauteur) et de dessus (profondeur) : elles suivent le modèle sans
  référence d'arête, ce qui lève le risque du § 3.
- **P-b** (fait) : cartouche (`features/drawing_title.py`, `core/drawing/_title.py` : cases du
  gabarit reconnues par leurs noms usuels, case inconnue jamais touchée), réglages
  (`features/drawing_settings.py`), commandes `Menuiserie_Drawing` et `Menuiserie_DrawingPdf`,
  panneau `gui/task_panels/drawing.py`, export PDF `gui/drawing_pdf.py`. Sans sélection, le plan
  dessine les ensembles de plus haut niveau et les pièces libres du document.
- **Retours du 2026-11-13** : groupe de vues centré dans la place libre au-dessus du cartouche ;
  gabarits français de l'atelier (`core/drawing/_sheet.py`, `tools/generer_gabarits.py`, cases
  `drawing_title`, `client`, `quote`, `material`, `document_type`, `scale`, `date`, `author`) ;
  jv choisit face, coupe verticale, coupe horizontale (au milieu du meuble) et perspective à la
  place des vues de dessus et de gauche.
- **P-c** (2026-11-13) : `features/drawing_parts.py`, `core/drawing/_machining.py`, commande
  `Menuiserie_PartDrawings`. Une page par pièce distincte (matériau, cotes et usinages aux mêmes
  places), vues dans le repère de la pièce, trois cotes d'étendue. Les usinages sont un tableau
  (`TechDraw::DrawViewAnnotation`) et non des cotes rattachées : des cotes sur les arêtes d'un
  usinage dépendraient de la numérotation des arêtes projetées (risque du § 3) ; le tableau est
  refait à chaque relance. Le PDF multi-pages est reporté : chaque page s'exporte seule par
  « Exporter le plan (PDF)… ».
- **Revue de la PR #247** (2026-11-13) : perspective de la pièce dans le coin libre à droite
  du bout, à sa propre échelle (au plus celle des vues cotées, qui gardent leur grande échelle) ;
  traits cachés montrés ; cotes de la face d'ensemble écartées au-delà des traits de coupe ;
  usinage débouchant écrit sur sa face avec l'épaisseur traversée ; perçage (droit ou en biais)
  placé au centre de son entrée, profondeur le long de son axe ; ajout détaché ignoré ; le
  tableau tronqué garde les usinages entiers et compte les usinages omis ; avertissement dans
  la vue rapport si le dessin ne tient pas même à la plus petite échelle.
- **Retour de jv du 2026-11-13 soir** (cotes superposées, tableau peu parlant, angles) :
  - tableau des usinages en mots de menuisier : mortaise, tenon, queues, logements de queue,
    rainure, languette, feuillure, entaille à mi-bois, arasement, perçage de tourillon… (plus
    de « ajout » ni d'« enlèvement »), taille vue de la face d'entrée, longueur d'un tenon ou
    d'une queue, nombres à la française ;
  - lignes propres à l'assemblage, lues dans ses valeurs effectives : angle et pente des queues
    d'aronde, largeur des queues en pointe et à l'épaulement, griffes ; angle d'un onglet ;
    tourillons (nombre, diamètre, longueur) ; bout coupé en biais (angle de coupe, lame) ;
  - cotes écartées de leur vue selon la taille du texte des cotes réglée dans TechDraw (lue,
    jamais changée) et selon la pièce réelle (queues et tenons qui dépassent) ; place réservée
    aux cotes au-dessus et à gauche de la face dans la mise en page ;
  - face du plan de l'ensemble : chaîne de cotes de détail en largeur et en hauteur (début et fin
    de chaque pièce, points trop proches fusionnés) et angle des pièces en biais. Ces cotes sont
    posées entre deux points (`TechDraw.makeDistanceDim3d`) : elles ne suivent pas le modèle,
    relancer la commande les refait (ADR 0053, amendement du 2026-11-13).
