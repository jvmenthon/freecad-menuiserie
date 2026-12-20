# SPDX-License-Identifier: LGPL-2.1-or-later
"""Façade publique de l'atelier pour les scripts et la console Python de FreeCAD.

Exemple (console) ::

    from freecad.menuiserie.api import make_wood_part

    planche = make_wood_part(800, 200, 22, "chene")
    planche.Length = 1000

Pièce en bois, forme dessinée avec Sketcher / PartDesign (PD-b) ::

    from freecad.menuiserie.api import make_shaped_part, reset_shaped_axes

    pied = make_shaped_part(corps, "chene", mark="P1")  # corps : PartDesign::Body
    pied.Length  # cotes d'encombrement, en lecture seule, qui suivent le dessin

Assemblage (J3) ::

    from freecad.menuiserie.api import make_mortise_tenon

    assemblage = make_mortise_tenon(montant, traverse, tenon_thickness=8)

Ensemble (J4) ::

    from freecad.menuiserie.api import make_furniture, resize_furniture

    bureau, avertissements = make_furniture([plateau, joue_g, joue_d, voile], label="Bureau")
    avertissements = resize_furniture(bureau, depth=800)

Fermer le caisson autour d'une pièce existante, le dessous ou le dessus (ADR 0064) ::

    from freecad.menuiserie.api import ClosingJoinery, make_closed_carcass

    caisson, avertissements = make_closed_carcass(dessous, height=720, joinery=ClosingJoinery.MITER)

Répétition (R-b1) ::

    from freecad.menuiserie.api import RepeatParams, dissociate, edit_repeat, make_repeat

    lames = make_repeat([lame], RepeatParams(count=9, step=120, axis="Y"))
    edit_repeat(lames, RepeatParams(count=12, step=100, axis="Y"))
    dissociate(copie)  # la copie devient une pièce libre

Exemples détaillés dans les docstrings des modules privés : ``_api/repair.py`` (ADR 0074),
``_api/repeat.py`` (ADR 0045, 0047), ``_api/machining.py`` (ADR 0083).

Liste de débit (J2) ::

    from freecad.menuiserie.api import export_cut_list_csv, make_cut_list

    feuille = make_cut_list(doc)  # feuille « Liste de débit », réécrite à chaque recalcul
    export_cut_list_csv(doc, "/chemin/debit.csv", objects=[caisson])

Plan de l'ensemble (issue #153, ADR 0053) : page TechDraw, quatre vues et cotes hors tout ::

    from freecad.menuiserie.api import DrawingOptions, make_overall_drawing

    page = make_overall_drawing(doc, [bureau])  # format de la configuration (A3 paysage)
    make_overall_drawing(doc, [bureau], DrawingOptions(page_format="A4", client="Dupont"))

Façade seule : le code est dans le paquet privé ``_api/`` (``wood``, ``joints``, ``furniture``,
``cutlist``, ``drawing``, ``repair``), les seuls modules hors de ``gui/`` autorisés à importer
``gui/``, seulement si l'interface est chargée (``App.GuiUp``) : ils marchent dans ``freecadcmd``.
"""

from __future__ import annotations

from freecad.menuiserie._api.cutlist import (
    count_unmarked_parts,
    cut_list_html,
    cut_list_of,
    export_cut_list_csv,
    export_cut_list_pdf,
    make_cut_list,
    number_marks,
)
from freecad.menuiserie._api.drawing import (
    DrawingOptions,
    make_exploded_drawing,
    make_overall_drawing,
    make_part_drawings,
)
from freecad.menuiserie._api.edges import (
    add_edge_profile,
    edge_profiles_of,
    remove_edge_profile,
    set_edge_profile,
)
from freecad.menuiserie._api.furniture import (
    add_to_furniture,
    align_faces,
    delete_furniture,
    furniture_of,
    make_carcass,
    make_closed_carcass,
    make_furniture,
    move_furniture,
    rebind_furniture,
    remove_from_furniture,
    rename,
    resize_furniture,
    rotate_furniture,
    set_distance,
    set_edge_distance,
    set_furniture_material,
    set_member_options,
    unlock_and_resize,
    unlock_and_set_thickness,
)
from freecad.menuiserie._api.joints import (
    close_gap,
    closing_options,
    make_biscuits,
    make_dovetail,
    make_dowels,
    make_drawer_slide,
    make_foot,
    make_half_lap,
    make_loose_tenons,
    make_miter,
    make_mortise_tenon,
    make_rabbet,
    make_room_for_slide,
    make_shelf_pins,
    make_tongue_groove,
    slide_shortfall,
)
from freecad.menuiserie._api.machining import (
    MachiningReference,
    apply_machining_relative,
    clear_machining_reference,
    clear_machining_relative,
    machining_reference,
    machining_relative,
    machinings_of,
    make_cutout,
    make_drilling,
    make_footprint,
    remove_machining,
    set_footprint,
    set_machining,
    set_machining_reference,
    set_machining_relative,
    through_parts,
)
from freecad.menuiserie._api.machining_contour import (
    contour_machining,
    machining_contour,
    make_contour,
    set_contour,
)
from freecad.menuiserie._api.machining_fixed import (
    clear_machining_size_expression,
    machining_constraint,
    release_machining_dimension,
    set_machining_size_expression,
)
from freecad.menuiserie._api.machining_sketch import (
    clear_machining_sketch,
    machining_sketch,
    make_sketch_cut,
    new_sketch_on_face,
    set_sketch_cut,
    set_sketch_datum,
    sketch_datums,
    sketch_face,
)
from freecad.menuiserie._api.machining_sketch_share import make_sketch_independent, sketch_users
from freecad.menuiserie._api.repair import repair_joints
from freecad.menuiserie._api.repeat import dissociate, edit_repeat, make_repeat, repeat_of
from freecad.menuiserie._api.wood import (
    make_shaped_part,
    make_shaped_parts,
    make_wood_part,
    reset_shaped_axes,
)
from freecad.menuiserie.core.cutlist import FRENCH_CSV, INTERNATIONAL_CSV
from freecad.menuiserie.core.drawing import Orientation
from freecad.menuiserie.core.machining import (
    Anchor,
    Anchored,
    ArcMode,
    ContourCut,
    ContourPoint,
    Corner,
    CornerKind,
    CornerParams,
    Cutout,
    CutoutFamily,
    Drilling,
    Face,
    Footprint,
    GrooveParams,
    HoleFamily,
    HoleParams,
    NotchParams,
    NotchSide,
    Series,
    SeriesDirection,
    SeriesKind,
    ShapeAnchor,
    ShapeKind,
    ShapeParams,
    SketchCut,
    SketchDatum,
    Slot,
    Spacing,
    Vertex,
    system32,
)
from freecad.menuiserie.core.machining.relative import Relative, RelativeRead
from freecad.menuiserie.core.repeat import (
    AxisRepeat,
    RepeatAxis,
    RepeatMode,
    RepeatParams,
    SpacingMode,
)
from freecad.menuiserie.core.templates.carcass import CarcassJoinery, CarcassParams
from freecad.menuiserie.core.templates.closing_params import (
    BackJoinery,
    ClosingJoinery,
    ClosingParams,
    ClosingRole,
)
from freecad.menuiserie.core.templates.closing_params import Element as ClosingElement
from freecad.menuiserie.features.closing import closing_params
from freecad.menuiserie.features.furniture_bindings import LockedPiecesError
from freecad.menuiserie.features.joint_repair_model import RepairOutcome, SolutionKind
from freecad.menuiserie.features.joint_repair_skip import action_key
from freecad.menuiserie.features.joints.feasible import joint_problem
from freecad.menuiserie.features.machined_part import (
    blank_of,
    is_machined_part,
    machined_part_of,
    remove_machined_part,
)
from freecad.menuiserie.features.picked import PickedElement
from freecad.menuiserie.features.repeat_stop import Stop
from freecad.menuiserie.features.shaped_part import is_shaped_part, is_timber
from freecad.menuiserie.kit.resolve import LoopPolicy

__all__ = [
    "FRENCH_CSV",
    "INTERNATIONAL_CSV",
    "Anchor",
    "Anchored",
    "ArcMode",
    "AxisRepeat",
    "BackJoinery",
    "CarcassJoinery",
    "CarcassParams",
    "ClosingElement",
    "ClosingJoinery",
    "ClosingParams",
    "ClosingRole",
    "ContourCut",
    "ContourPoint",
    "Corner",
    "CornerKind",
    "CornerParams",
    "Cutout",
    "CutoutFamily",
    "DrawingOptions",
    "Drilling",
    "Face",
    "Footprint",
    "GrooveParams",
    "HoleFamily",
    "HoleParams",
    "LockedPiecesError",
    "LoopPolicy",
    "MachiningReference",
    "NotchParams",
    "NotchSide",
    "Orientation",
    "PickedElement",
    "Relative",
    "RelativeRead",
    "RepairOutcome",
    "RepeatAxis",
    "RepeatMode",
    "RepeatParams",
    "Series",
    "SeriesDirection",
    "SeriesKind",
    "ShapeAnchor",
    "ShapeKind",
    "ShapeParams",
    "SketchCut",
    "SketchDatum",
    "Slot",
    "SolutionKind",
    "Spacing",
    "SpacingMode",
    "Stop",
    "Vertex",
    "action_key",
    "add_edge_profile",
    "add_to_furniture",
    "align_faces",
    "apply_machining_relative",
    "blank_of",
    "clear_machining_reference",
    "clear_machining_relative",
    "clear_machining_size_expression",
    "clear_machining_sketch",
    "close_gap",
    "closing_options",
    "closing_params",
    "contour_machining",
    "count_unmarked_parts",
    "cut_list_html",
    "cut_list_of",
    "delete_furniture",
    "dissociate",
    "edge_profiles_of",
    "edit_repeat",
    "export_cut_list_csv",
    "export_cut_list_pdf",
    "furniture_of",
    "is_machined_part",
    "is_shaped_part",
    "is_timber",
    "joint_problem",
    "machined_part_of",
    "machining_constraint",
    "machining_contour",
    "machining_reference",
    "machining_relative",
    "machining_sketch",
    "machinings_of",
    "make_biscuits",
    "make_carcass",
    "make_closed_carcass",
    "make_contour",
    "make_cut_list",
    "make_cutout",
    "make_dovetail",
    "make_dowels",
    "make_drawer_slide",
    "make_drilling",
    "make_exploded_drawing",
    "make_foot",
    "make_footprint",
    "make_furniture",
    "make_half_lap",
    "make_loose_tenons",
    "make_miter",
    "make_mortise_tenon",
    "make_overall_drawing",
    "make_part_drawings",
    "make_rabbet",
    "make_repeat",
    "make_room_for_slide",
    "make_shaped_part",
    "make_shaped_parts",
    "make_shelf_pins",
    "make_sketch_cut",
    "make_sketch_independent",
    "make_tongue_groove",
    "make_wood_part",
    "move_furniture",
    "new_sketch_on_face",
    "number_marks",
    "rebind_furniture",
    "release_machining_dimension",
    "remove_edge_profile",
    "remove_from_furniture",
    "remove_machined_part",
    "remove_machining",
    "rename",
    "repair_joints",
    "repeat_of",
    "reset_shaped_axes",
    "resize_furniture",
    "rotate_furniture",
    "set_contour",
    "set_distance",
    "set_edge_distance",
    "set_edge_profile",
    "set_footprint",
    "set_furniture_material",
    "set_machining",
    "set_machining_reference",
    "set_machining_relative",
    "set_machining_size_expression",
    "set_member_options",
    "set_sketch_cut",
    "set_sketch_datum",
    "sketch_datums",
    "sketch_face",
    "sketch_users",
    "slide_shortfall",
    "system32",
    "through_parts",
    "unlock_and_resize",
    "unlock_and_set_thickness",
]
