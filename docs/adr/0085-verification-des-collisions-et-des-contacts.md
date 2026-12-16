# ADR 0085 — Vérification des collisions, des contacts sans assemblage et des pièces non tenues

- Statut : **accepté** (jv : demande du 2026-12-10 ; choix du 2026-12-15 : tableau maquette B,
  icône B, Q1 assemblage « Collage », Q7, Q8 ; Q2 à Q6 le 2026-12-16, recommandations retenues)
- Date : 2026-12-10
- Issue : #307
- Spécification : [docs/specs/verifier-collisions-et-assemblages.md](../specs/verifier-collisions-et-assemblages.md)
- ADR liés : [0006](0006-piece-brute-et-piece-usinee.md), [0007](0007-compatibilite-avec-les-autres-ateliers.md),
  [0024](0024-assemblages-entre-pieces-en-biais.md), [0044](0044-repetition-d-ensembles-et-liaisons-des-copies.md),
  [0046](0046-arbre-simplifie-mode-simple.md), [0069](0069-configuration-de-l-atelier-modules-et-dossier.md),
  [0077](0077-assemblage-defait-sans-erreur-freecad.md), [0082](0082-panneau-de-tache-par-document.md),
  [0084](0084-freecad-26-3-minimum.md), 0083 (Empreinte, PR #300)

## Contexte

jv veut savoir si deux pièces se chevauchent (il manque un assemblage ou une découpe) ou se
touchent sans assemblage ; puis (2026-12-15) si une pièce est dans le vide ou n'est tenue par
aucun assemblage. L'atelier sait déjà classer deux **planches** (`core.contact.relation` :
contact, chevauchement, écart, en biais compris) et repérer deux pièces proches
(`core.near_gap`), mais seulement pour une paire choisie, sur les boîtes des pièces brutes. Il ne
sait pas parcourir un document entier, ni tenir compte des usinages (une mortaise rend légitime
le tenon qui y entre), des pièces en bois de forme quelconque, des copies de répétition ou des
Std Parts imbriqués.

Comparer toutes les paires avec OCC coûte O(n²) opérations booléennes : inutilisable au-delà de
quelques dizaines de pièces. Les logiciels de CAO séparent d'ailleurs les deux cas (Onshape,
SolidWorks : volume d'interférence en rouge, faces coïncidentes à part). Aucune fonction de
FreeCAD réutilisable par l'atelier n'a été trouvée (à revérifier en IC-b, atelier Assembly de
26.3 compris) : l'atelier s'appuie seulement sur les opérations OCC de `Part`.

## Décision

1. **Formes comparées = formes affichées**, à leur placement global : pièce usinée si elle
   existe (le tenon entre dans une mortaise déjà creusée : pas de collision), sinon brute ;
   pièces en bois ; copies liées. Quincaillerie, pièces rapportées (tourillons…) et solides des
   autres ateliers sont exclus par défaut.
2. **Trois étages** : (a) pré-filtre par boîtes englobantes élargies de la tolérance, balayage et
   élagage sur un axe ; (b) chemin exact sans OCC pour deux planches sans usinage
   (`core.contact.relation`) ; (c) OCC (`common`, `distToShape`) pour le reste, avec un cache par
   paire invalidé par l'identité des formes et des placements.
3. **Seuils** : collision si volume commun > 1 mm³ et plus petite dimension > `CONTACT_TOLERANCE_MM` ;
   contact si distance ≤ `CONTACT_TOLERANCE_MM` et surface ≥ 100 mm². Réglables dans la
   configuration de l'atelier (ADR 0069).
4. **Contact déclaré** = assemblage de l'atelier entre les deux pièces (même défait, ADR 0077 :
   le rapport renvoie alors vers « Réparer les assemblages »), Collage compris, ou Empreinte.
   Une paire répétée à l'identique sur des copies est regroupée en une ligne.
5. **Pièces non tenues, par graphe et sans géométrie de plus** : les contacts et collisions
   trouvés en 2 donnent les « meubles physiques » (composantes connexes) ; les liaisons
   (assemblages qui tiennent, Collage compris, coulisses, Empreintes) donnent les groupes tenus.
   Dans chaque meuble physique, tout groupe hors du groupe principal est « non tenu ». Le groupe
   principal est celui qui est le plus haut dans la hiérarchie du panneau Structure (niveau du
   groupe = profondeur de sa pièce la moins profonde ; une pièce d'un ensemble passe avant
   celles de ses sous-ensembles) ; à niveau égal, celui dont la boîte englobante globale a le
   plus grand volume (jv, 2026-12-15). La hiérarchie est lue par `core/structure/tree.py`, sans
   nouvelle donnée dans le document ; une pièce sans aucun contact est « dans le
   vide », avec la distance à la plus proche (`core.near_gap` au-dessous de 20 mm). Logique pure
   dans `core/interference/`, union-find en O(n α(n)). Un **jeu** (écart voulu) ne crée ni
   contact ni collision : une pièce avec jeu est tenue par ses liaisons, quel que soit l'écart.
6. **Lecture seule** : la vérification n'ajoute aucun objet et ne modifie rien ; la mise en
   évidence est faite de nœuds Coin temporaires retirés à la fermeture. Seules les actions du
   tableau créent des objets, par les commandes d'assemblage existantes.
7. **Collage = un assemblage, pas une marque** (Q1, jv 2026-12-15 : « il faut ajouter le simple
   collage dans les assemblages ») : nouveau type `JointKind.GLUE` (commande `Menuiserie_Glue`,
   « Collage »), au plan d'usinage vide, faisable seulement si les pièces se touchent par une
   face, sinon défait (ADR 0077). Un contact sans assemblage se règle donc toujours par un
   assemblage, Collage compris : il apparaît dans Structure, se répare, suit les copies, et le
   tableau propose « Coller » sur chaque contact sans assemblage. Aucune marque sur les pièces.
8. **Modules** : `core/interference/` (pur Python, réutilisable dans un autre atelier :
   candidats, classement, regroupement, rapport), `features/interference.py` (document et OCC
   derrière un protocole `ShapeOracle`), **tableau ancré non modal** (`QDockWidget`, maquette B :
   pas un panneau de tâche, ne grise aucune commande, un rapport gardé par document et celui du
   document actif affiché, ADR 0082) et commande
   `Menuiserie_CheckInterferences` dans la barre « Assemblages », icône **B** (tablette contre une
   joue, face de contact orange, loupe ; moteur `tools/icones_svg.py`). API publique en lecture seule
   `api.check_interferences`.
9. **Pas de fil d'exécution** : le calcul tourne par paquets dans la boucle Qt, avec progression
   et arrêt au-delà d'une seconde.

## Conséquences

- Un cadre correctement assemblé ne produit aucune alerte : les tests d'intégration le vérifient
  sur les assemblages existants (tenon-mortaise, feuillure, rainure-languette, tourillons,
  queue d'aronde, onglet, mi-bois).
- Le coût est porté par les seules paires candidates ; 500 pièces visées en moins de 2 s.
- Un usinage mal réglé (tenon plus long que la mortaise) apparaît comme « collision malgré un
  assemblage » : utile, mais à distinguer clairement dans le texte du rapport.
- Le Collage est un nouveau type d'assemblage (lot GL, avant le tableau, sous-issue #311) ;
  icône G choisie par jv le 2026-12-16 (cordon de colle sur la tranche, petit bidon).

## Options écartées

- **OCC sur toutes les paires** : trop lent.
- **Marque sur les pièces qui accepte un contact sans assemblage** : invisible dans Structure et aux plans ; remplacée
  par l'assemblage Collage (jv, 2026-12-15).
- **Comparer les brutes** : signalerait chaque tenon comme collision.
- **Objet « Vérification » enregistré dans le document** : alourdit le fichier et gêne les autres
  ateliers ; le rapport se recalcule en quelques secondes.
- **Panneau de tâche** (maquette A) et **section dans Structure** (maquette C) : non retenus par
  jv (2026-12-15) ; le tableau ancré reste ouvert pendant le travail.
- **Calcul dans un fil séparé** : OCC et le document FreeCAD ne sont pas sûrs entre fils.

## Choix de jv (Q2 à Q6, 2026-12-16)

- **Q2** Portée : la sélection si des éléments sont sélectionnés, sinon tout le document.
- **Q3** Déclenchement : commande, puis revérification auto tant que le tableau est ouvert.
- **Q4** Solides d'autres ateliers : exclus.
- **Q5** Seuils : 0,01 mm, 1 mm³, 100 mm², paramétrables (configuration de l'atelier).
- **Q6** Quincaillerie : exclue des collisions et contacts ; les coulisses comptent comme liaison.
