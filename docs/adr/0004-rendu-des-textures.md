# ADR 0004 — Rendu des textures des matériaux

- Statut : accepté (lot J1d)
- Date : 2026-10-20
- Spécification : [docs/specs/J1-piece-de-bois.md](../specs/J1-piece-de-bois.md), § 4.6 et
  critères D1 à D7
- ADR liés : [0002 — Bibliothèque de matériaux](0002-bibliotheque-de-materiaux.md) (champ
  `texture`), [0003 — Modèle de la pièce de bois](0003-modele-de-la-piece-de-bois.md) (repère
  local, sens du fil, contrat de persistance)

## Contexte

jv veut voir les pièces avec « des textures, pas juste une couleur ». Depuis J1a, un matériau
peut déclarer une `texture` : une image (chemin absolu résolu, confiné au dossier de la
bibliothèque) et la taille réelle qu'elle couvre en mm, le fil du bois suivant la largeur de
l'image. Il reste à l'afficher dans la vue 3D de FreeCAD 1.0 et 1.1 :

- à l'**échelle réelle** (une image de 600 mm doit couvrir 600 mm de pièce, quelle que soit sa
  taille) et **dans le sens du fil** de la pièce (`GrainDirection`, relatif au repère local) ;
- sans casser l'ouverture des documents dans `freecadcmd` ni sur une machine qui n'a pas l'image ;
- avec la couleur du matériau comme secours, sans exception.

Options étudiées :

1. **Textures natives de FreeCAD** (`ShapeAppearance` / `App::Material` munis d'une image) : en
   1.0, le code d'application d'une texture 2D de `ViewProviderTextureExtension` est désactivé
   (`#if 0`) et aucune coordonnée de texture n'est générée ; inutilisable aujourd'hui.
2. **`SoTextureCoordinateCube` / `SoTextureCoordinateSphere`** de Coin : projections normalisées sur
   la boîte englobante, donc pas d'échelle réelle (l'image s'étire avec la pièce).
3. **Coordonnées UV par sommet** (`SoTextureCoordinate2`) calculées sur le maillage produit par
   FreeCAD : exactes par face, mais dépendantes de la structure interne du graphe de scène de
   `ViewProviderPartExt`, qui change entre versions, et à recalculer à chaque recalcul.
4. **Nœuds Coin propres à l'atelier** : un `SoTextureCoordinatePlane` (projection plane en
   coordonnées locales) et un `SoTexture2`, insérés par le ViewProvider avant le sélecteur de
   modes d'affichage.

Pour charger l'image : `SoTexture2.filename` dépend de la bibliothèque `simage`, absente de
certaines compilations de Coin ; Qt (`QImageReader`) est toujours présent dans l'interface.

## Décision

1. **Option 4.** Le ViewProvider insère dans `vobj.RootNode`, juste avant `vobj.SwitchNode`, un
   `SoSwitch` nommé `MenuiserieTexture` contenant un `SoTextureCoordinatePlane` propre à la pièce
   et un `SoTexture2` partagé (sur l'unité de texture 1 depuis l'ADR 0086). Projection en mm⁻¹
   dans le repère local : S = coordonnée selon l'axe du fil / largeur de l'image, T = somme des
   deux autres coordonnées / hauteur de l'image.
   Parement et chants parallèles au fil sont justes et à l'échelle ; le bois de bout montre une
   bande étirée (limite acceptée). La projection ne dépend ni des cotes ni du `Placement`.
2. **Modèle `MODULATE` sur une couleur diffuse blanche** : la texture garde ses vraies couleurs
   et l'éclairage de la scène (les modèles `DECAL`/`REPLACE` perdraient l'ombrage). Le
   ViewProvider devient seul responsable de la couleur diffuse de `ShapeAppearance` : blanc quand
   une texture est affichée, sinon la couleur du matériau.
3. **Couleur de secours persistée dans une propriété de vue masquée `MaterialColor`**, écrite au
   choix du matériau (instantané, comme la masse volumique de l'ADR 0002) : sans elle, un plan
   ouvert sans l'image, ou sans le matériau, s'afficherait en blanc.
4. **La texture n'est pas enregistrée** dans le document : elle est recalculée depuis la
   bibliothèque locale à l'ouverture (`finishRestoring`) et à chaque changement de `MaterialId` ou
   de `GrainDirection`. Aucune propriété n'est ajoutée à `WoodPart` (`Version` reste 1).
5. **Fichier ouvert une seule fois, décodé en mémoire par Qt dans `gui/` uniquement**
   (`core/texture_file.py`, audit de sécurité) : à chaque ouverture, le chemin est résolu et doit
   rester dans le dossier de la bibliothèque (`Texture.folder`, résolu au chargement : un lien
   interne est accepté, un lien ou un dossier remplacé depuis le chargement et qui mène dehors
   est refusé) ; la cible est ouverte avec `O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC`, contrôlée par
   `fstat` (fichier ordinaire, ≤ 16 Mio) et lue une fois ; Qt décode ces octets
   (`QImageReader` sur un `QBuffer`) et ne rouvre jamais le fichier par son nom. Décodeur PNG ou
   JPEG imposé par l'extension (détection automatique désactivée), dimensions ≤ 4 096 pixels
   lues dans l'en-tête avant décodage, conversion en RGB opaque. Les octets sont contrôlés
   avant décodage selon le format (`core/image_checks.py`) : un JPEG de plus de 100 balayages
   est refusé (un JPEG progressif aux milliers de balayages vides coûte ≈ 2 ms par balayage à
   4 096 × 4 096 pixels, soit des minutes d'interface figée ; un JPEG progressif ordinaire en
   compte une dizaine) ; un PNG dont les blocs `IDAT` se décompressent au-delà de la taille
   brute exacte annoncée par `IHDR` est refusé (bombe de décompression), la décompression de
   contrôle s'arrêtant à cette taille plus un octet, par morceaux d'au plus 1 Mio oubliés
   aussitôt. La taille brute est calculée exactement, entrelacement Adam7 compris (sept passes
   aux dimensions connues) : aucune borne approchée n'est nécessaire.
6. **Un nœud `SoTexture2` par fichier image**, partagé par toutes les pièces (cache poids-mouche
   explicite et réinitialisable de `gui/textures.py`, clé = périphérique, inode, taille et date
   du fichier ouvert : deux liens physiques partagent le nœud) : une seule copie en mémoire
   graphique. Les échecs sont mémorisés aussi : un seul avertissement par image et par session.
   La mémoire est bornée par un **budget global de 256 Mio** de pixels décodés vivants
   (`core/budget_cache.py`), qui compte aussi les nœuds oubliés par le cache mais encore
   affichés par une pièce (références faibles) : au-delà, la pièce garde la couleur du matériau,
   avec un seul avertissement ; une texture masquée rend sa place.
7. Logique testable hors interface : projection et choix couleur/texture dans `core/appearance.py`,
   ouverture confinée dans `core/texture_file.py`, contrôle du fichier (ouverture sans lecture)
   dans `features/appearance.py` ; `gui/` ne fait que décoder et brancher.

## Conséquences

- Les pièces s'affichent avec leur veinage, à l'échelle et dans le sens du fil, sur FreeCAD 1.0 et
  1.1, sans dépendre de `simage` ni de la structure interne de `ViewProviderPartExt`.
- Les fichiers `.FCStd` restent légers et portables : aucune image embarquée ; sur une autre
  machine, la texture apparaît si la bibliothèque la fournit, sinon la couleur enregistrée.
- Une couleur choisie à la main sur une pièce est remplacée au prochain changement de matériau ou
  à la réouverture : la couleur diffuse appartient au ViewProvider. Une option « utiliser la
  couleur du matériau » (comme dans l'atelier BIM) pourra s'ajouter si le besoin apparaît.
- Toutes les pièces d'un matériau commencent l'image à leur coin d'origine ; le bois de bout n'est
  pas représenté fidèlement. Une projection plus riche (par face, décalage par pièce) pourra
  remplacer celle-ci sans toucher au document, puisque rien de la texture n'y est enregistré.
- Le jour où FreeCAD applique lui-même les textures de `ShapeAppearance`, la bascule ne concerne
  que le ViewProvider ; `MaterialColor` reste la couleur de secours.
- La vérification automatique porte sur le graphe de scène (le rendu hors écran n'est pas garanti
  en CI) ; l'aspect visuel est vérifié à la main sur 1.0 et 1.1 à chaque évolution du rendu.

## Limites

- **Pièce texturée blanche hors de l'atelier.** Le blanc de base du modèle `MODULATE` est écrit
  dans `ShapeAppearance`, donc enregistré : un plan ouvert sans l'atelier, ou exporté avec ses
  couleurs, montre les pièces texturées en blanc (`MaterialColor` garde la couleur du matériau).
  Garder `ShapeAppearance` à la couleur du matériau et obtenir le blanc dans les nœuds Coin de
  l'atelier a été essayé (audit de sécurité J1d, remarque du testeur) et **écarté** :
  - un `SoMaterial` blanc avec `setOverride(TRUE)` dans le `SoSwitch` `MenuiserieTexture` blanchit
    bien les faces, mais aussi les arêtes, dont la couleur vient d'un `SoMaterial` du
    `ViewProviderPartExt` placé sous `SwitchNode` : les arêtes prennent la couleur de la texture
    (rendu mesuré hors écran : arêtes à (0, 200, 0) au lieu de (0, 20, 0) sur 1.1, confondues
    avec les faces sur 1.0), ce qui casse le critère D7 (« arêtes visibles en Flat Lines ») ;
    un remplacement limité aux faces exigerait d'insérer un nœud dans la structure interne de
    `ViewProviderPartExt`, que la décision 1 écarte ;
  - écrire directement le `SoMaterial` des faces du ViewProvider dépend de cette même structure
    interne et serait réécrit par FreeCAD à chaque modification de `ShapeAppearance` ;
  - corriger la couleur seulement à l'enregistrement (observateur du document) marquerait le
    document modifié juste après chaque enregistrement et ne couvrirait pas les exports ;
  - diviser les pixels de la texture par la couleur du matériau sature les zones plus claires
    que cette couleur et empêcherait de partager un nœud entre matériaux.
  La bascule sur les textures natives de FreeCAD (Conséquences) lèvera cette limite.
- **Confinement et dossiers intermédiaires.** `O_NOFOLLOW` ne protège que le dernier composant :
  un dossier intermédiaire remplacé par un lien entre la résolution et l'ouverture (fenêtre de
  quelques microsecondes) n'est pas détecté. Il faudrait ouvrir chaque composant relativement
  au précédent (`dir_fd`), indisponible sous Windows ; le risque est faible, l'attaquant devant
  déjà pouvoir écrire dans le dossier de la bibliothèque, et le fichier reste borné par `fstat`
  et décodé en mémoire.
- **JPEG.** Le compte des marqueurs `FF DA` porte sur tous les octets : un segment de métadonnées
  (vignette EXIF, profil ICC) qui contient ces deux octets est compté aussi. Le compte ne peut
  que surestimer, d'où, au pire, le refus d'un JPEG légitime aux métadonnées exceptionnelles.
- **Blocs `IDAT` au-delà de la fin du flux zlib.** Les données placées après la fin du flux
  compressé ne sont pas décompressées par le contrôle et ignorées par le décodeur : elles ne
  coûtent rien et ne sont pas refusées. Un PNG aux données plus courtes qu'annoncé est laissé au
  décodeur de Qt.
