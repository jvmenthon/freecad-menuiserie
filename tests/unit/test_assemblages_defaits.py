# SPDX-License-Identifier: LGPL-2.1-or-later
"""Assemblages défaits par un déplacement, au relâchement (ADR 0026, B7 modifié), sans FreeCAD :
essai du plan avant tout recalcul, choix injecté, suppression avec les pièces usinées, annulation,
et branchement de la fenêtre dans le glissement et le panneau de distance."""

from __future__ import annotations

import sys
import types
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from tests.unit.aides import ROOT
from tests.unit.aides_freecad import simulated_freecad

GUI = ROOT / "freecad" / "menuiserie" / "gui"


class Document:
    """Document de test : garde les noms supprimés et retire les liens des pièces usinées."""

    def __init__(self, machined: list[Any]) -> None:
        self.removed: list[str] = []
        self.machined = machined
        self.destroyed: set[str] = set()

    def getObject(self, name: str) -> Any:
        return None if name in self.destroyed else name

    def removeObject(self, name: str) -> None:
        self.removed.append(name)
        for part in self.machined:
            part.Joints = [joint for joint in part.Joints if joint.Name != name]


def joint(name: str, document: Document, host: Any = None, guest: Any = None) -> SimpleNamespace:
    return SimpleNamespace(
        Name=name,
        Label=name,
        State=[],
        Document=document,
        HostPart=host,
        GuestPart=guest,
        impossible=False,
    )


@pytest.fixture
def module(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """``features.drag_joints`` avec ``plan_for`` et ``is_joint`` de test : un assemblage dont
    ``impossible`` est vrai lève ``ValueError`` comme le vrai plan."""
    with simulated_freecad(monkeypatch):
        from freecad.menuiserie.features import drag_joints

        def plan_for(item: Any) -> None:
            if item.impossible:
                raise ValueError("impossible")

        monkeypatch.setattr(drag_joints, "plan_for", plan_for)
        monkeypatch.setattr(drag_joints, "is_joint", lambda obj: hasattr(obj, "impossible"))
        yield drag_joints


def scene(module: ModuleType, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Une pièce ``V`` (pièce usinée ``MV``), deux assemblages vers deux pièces voisines."""
    machined = SimpleNamespace(Name="MV", Joints=[], Finishes=[], Machinings=[])
    other = SimpleNamespace(Name="MJ", Joints=[], Finishes=[], Machinings=[])
    document = Document([machined, other])
    part = SimpleNamespace(Name="V", InList=[])
    neighbour = SimpleNamespace(Name="J")
    first = joint("Aronde", document, part, neighbour)
    second = joint("Tourillons", document, neighbour, part)
    machined.Joints, other.Joints = [first, second], [first, second]
    part.InList = [machined, first, second]
    monkeypatch.setattr(
        module, "machined_part_of", lambda p: {"V": machined, "J": other}.get(p.Name)
    )
    removed_parts: list[str] = []
    monkeypatch.setattr(module, "remove_machined_part", lambda m: removed_parts.append(m.Name))
    return SimpleNamespace(
        part=part,
        first=first,
        second=second,
        document=document,
        machined=machined,
        removed_parts=removed_parts,
    )


class Chooser:
    """Fonction de choix de test : garde les libellés reçus, répond ``answer``."""

    def __init__(self, answer: bool) -> None:
        self.answer = answer
        self.asked: list[list[str]] = []

    def __call__(self, labels: Any) -> bool:
        self.asked.append(list(labels))
        return self.answer


# --- Essai avant recalcul ---------------------------------------------------------------------


def test_assemblages_impossibles_trouves_sans_recalcul(
    module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    s = scene(module, monkeypatch)
    assert module.broken_joints(s.part) == []
    s.second.impossible = True
    assert module.broken_joints(s.part) == [s.second]


def test_assemblage_deja_defait_avant_le_deplacement_ne_compte_pas(
    module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    s = scene(module, monkeypatch)
    s.first.impossible = s.second.impossible = True
    assert module.broken_joints(s.part, frozenset({"Aronde"})) == [s.second]


# --- Choix ------------------------------------------------------------------------------------


def test_rien_n_est_demande_si_tout_tient(
    module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    s = scene(module, monkeypatch)
    choose = Chooser(True)
    assert module.settle_joints(s.part, frozenset(), choose) == []
    assert choose.asked == [] and s.document.removed == []


def test_sans_fonction_de_choix_rien_n_est_decide(
    module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Script ou API : B7 d'origine, les assemblages restent (le recalcul prévient)."""
    s = scene(module, monkeypatch)
    s.first.impossible = True
    assert module.settle_joints(s.part, frozenset(), None) == []
    assert s.document.removed == []


def test_annuler_le_deplacement_ne_supprime_rien(
    module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    s = scene(module, monkeypatch)
    s.first.impossible = True
    choose = Chooser(False)
    with pytest.raises(module.DragCancelledError):
        module.settle_joints(s.part, frozenset(), choose)
    assert choose.asked == [["« Aronde »"]]
    assert s.document.removed == [] and s.removed_parts == []


def test_supprimer_l_assemblage_et_la_piece_usinee_devenue_vide(
    module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    s = scene(module, monkeypatch)
    s.first.impossible = s.second.impossible = True
    choose = Chooser(True)
    messages = module.settle_joints(s.part, frozenset(), choose)
    assert choose.asked == [["« Aronde »", "« Tourillons »"]]  # un seul choix pour tous
    assert s.document.removed == ["Aronde", "Tourillons"]
    assert s.removed_parts == ["MV", "MJ"]  # plus d'assemblage : pièces usinées retirées
    assert len(messages) == 1 and "« Aronde », « Tourillons »" in messages[0]
    assert "ont été supprimés" in messages[0]


def test_une_piece_usinee_qui_garde_un_assemblage_reste(
    module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    s = scene(module, monkeypatch)
    s.first.impossible = True
    [message] = module.settle_joints(s.part, frozenset(), Chooser(True))
    assert s.document.removed == ["Aronde"]
    assert s.removed_parts == []  # « Tourillons » tient encore sur les deux pièces usinées
    assert "a été supprimé" in message and "« Aronde »" in message


# --- Écriture du relâchement ------------------------------------------------------------------


@pytest.fixture
def drag(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    with simulated_freecad(monkeypatch):
        from freecad.menuiserie.features import part_drag

        yield part_drag


def release(drag: ModuleType, monkeypatch: pytest.MonkeyPatch, events: list[str]) -> Any:
    """Mémento de test : ``restore``, la liaison et le recalcul notent leur appel."""

    def note(name: str) -> list[str]:
        events.append(name)
        return []

    document = SimpleNamespace(recompute=lambda: note("recompute"))
    part = SimpleNamespace(Document=document, Thickness=SimpleNamespace(Value=18.0))
    memento = SimpleNamespace(
        part=part,
        thickness=18.0,
        invalid_joints=frozenset(),
        follows=SimpleNamespace(messages=list),
    )
    monkeypatch.setattr(drag, "restore", lambda m: note("restore"))
    monkeypatch.setattr(drag, "_relink", lambda m: note("relink"))
    monkeypatch.setattr(drag, "new_joint_warnings", lambda raw, invalid: [])
    return memento


def test_le_choix_precede_la_liaison_et_le_recalcul(
    drag: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    events: list[str] = []
    memento = release(drag, monkeypatch, events)

    def settle(part: Any, invalid: Any, choose: Any) -> list[str]:
        events.append("settle")
        return ["supprimé"]

    monkeypatch.setattr(drag, "settle_joints", settle)
    assert drag.end_drag(memento, object()) == ["supprimé", "supprimé"]
    assert events == ["settle", "relink", "settle", "recompute"]


def test_annuler_remet_la_piece_sans_recalcul(
    drag: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    events: list[str] = []
    memento = release(drag, monkeypatch, events)

    def settle(part: Any, invalid: Any, choose: Any) -> list[str]:
        raise drag.DragCancelledError

    monkeypatch.setattr(drag, "settle_joints", settle)
    with pytest.raises(drag.DragCancelledError):
        drag.end_drag(memento, object())
    assert events == ["restore"]  # la pièce revient ; ni liaison ni recalcul


# --- Branchement de la fenêtre ----------------------------------------------------------------


def source(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_le_glissement_et_le_panneau_de_distance_proposent_le_choix() -> None:
    states = source(GUI / "drag" / "states.py")
    assert "self.end(joint_choice.choose)" in states  # glissement : end_drag ; anneau : RO-d
    target = source(GUI / "drag" / "target.py")
    assert "end_drag(_part(memento), choose)" in target
    assert "end_rotation(_part(memento), choose)" in target
    assert "except DragCancelledError" in states
    panel = source(GUI / "task_panels" / "distance.py")
    assert "choose=joint_choice.choose" in panel
    assert "except DragCancelledError" in panel


class FakeMessageBox:
    """``QMessageBox`` de remplacement : garde le titre, le texte, les boutons et le bouton
    « cliqué » à l'appel de ``exec`` (``FakeMessageBox.clicked`` : ``"cancel"``, ``"remove"`` ou
    ``None`` pour Échap / fermeture, que Qt rend par le bouton d'échappement)."""

    Warning = "warning"
    Icon = SimpleNamespace(Information="information")
    RejectRole = "reject"
    DestructiveRole = "destructive"
    clicked = "remove"
    last: FakeMessageBox

    def __init__(self, _parent: Any = None) -> None:
        self.buttons: dict[str, str] = {}
        self.title = self.text = ""
        self.text_format: Any = None
        self.default: str | None = None
        self.escape: str | None = None
        self.pressed: str | None = None
        FakeMessageBox.last = self

    def setIcon(self, _icon: Any) -> None:
        pass

    def setTextFormat(self, text_format: Any) -> None:
        self.text_format = text_format

    def setWindowTitle(self, title: str) -> None:
        self.title = title

    def setText(self, text: str) -> None:
        self.text = text

    def addButton(self, label: str, role: str) -> str:
        self.buttons[role] = label
        return role

    def setDefaultButton(self, button: str) -> None:
        self.default = button

    def setEscapeButton(self, button: str) -> None:
        self.escape = button

    def exec(self) -> None:
        """Clic sur « Supprimer », sinon Échap : Qt rend alors le bouton d'échappement."""
        self.pressed = self.DestructiveRole if self.clicked == "remove" else self.escape

    def clickedButton(self) -> str | None:
        return self.pressed


@pytest.fixture
def joint_choice_gui(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """``gui/joint_choice`` importé avec ``FreeCADGui`` et ``PySide`` simulés (``QMessageBox`` :
    :class:`FakeMessageBox`) ; les modules importés sont retirés ensuite."""
    with simulated_freecad(monkeypatch):
        gui_module = types.ModuleType("FreeCADGui")
        gui_module.getMainWindow = lambda: None  # type: ignore[attr-defined]
        monkeypatch.setitem(sys.modules, "FreeCADGui", gui_module)
        pyside = types.ModuleType("PySide")
        pyside.QtGui = types.SimpleNamespace(QMessageBox=FakeMessageBox)  # type: ignore[attr-defined]
        pyside.QtCore = types.SimpleNamespace(  # type: ignore[attr-defined]
            Qt=types.SimpleNamespace(TextFormat=types.SimpleNamespace(PlainText="plain"))
        )
        monkeypatch.delitem(sys.modules, "freecad.menuiserie.kit.config.message_box", raising=False)
        monkeypatch.setitem(sys.modules, "PySide", pyside)
        monkeypatch.delitem(sys.modules, "freecad.menuiserie.gui.joint_choice", raising=False)
        FakeMessageBox.clicked = "remove"
        from freecad.menuiserie.gui import joint_choice

        try:
            yield joint_choice
        finally:
            sys.modules.pop("freecad.menuiserie.gui.joint_choice", None)
            sys.modules.pop("freecad.menuiserie.kit.config.message_box", None)  # lié au faux PySide


def test_la_fenetre_a_deux_boutons_et_annuler_par_defaut(joint_choice_gui: ModuleType) -> None:
    assert joint_choice_gui.ask(["« Aronde »"]) is True
    box = FakeMessageBox.last
    assert box.buttons == {
        FakeMessageBox.RejectRole: "Annuler le déplacement",
        FakeMessageBox.DestructiveRole: "Supprimer l'assemblage",
    }
    assert box.default == box.escape == FakeMessageBox.RejectRole  # annuler : défaut et Échap
    assert box.title == "Menuiserie : assemblage défait"
    assert box.text_format == "plain"  # S2 : les libellés du document ne sont jamais du HTML
    assert "« Aronde »" in box.text
    assert joint_choice_gui.ask(["« A »", "« B »"]) is True
    assert (
        FakeMessageBox.last.buttons[FakeMessageBox.DestructiveRole] == "Supprimer les assemblages"
    )


@pytest.mark.parametrize("ask_name", ["ask", "ask_removal"])
def test_echap_ou_annuler_ne_supprime_rien(joint_choice_gui: ModuleType, ask_name: str) -> None:
    FakeMessageBox.clicked = "cancel"
    asker = getattr(joint_choice_gui, ask_name)
    arguments = (["« A »"],) if ask_name == "ask" else ("« P »", ["« A »"])
    assert asker(*arguments) is False


def test_le_choix_remplacable_est_lu_a_l_appel(
    joint_choice_gui: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``choose`` délègue à ``chooser`` lu à l'appel : le glissement et le panneau de distance
    reçoivent ``choose``, les tests remplacent ``chooser`` hors écran."""
    asked: list[list[str]] = []
    monkeypatch.setattr(joint_choice_gui, "chooser", lambda labels: asked.append(list(labels)))
    assert joint_choice_gui.choose(["« A »"]) is False
    assert asked == [["« A »"]]


# --- Rotation du panneau de la pièce ----------------------------------------------------------


def rotating(module: ModuleType, monkeypatch: pytest.MonkeyPatch, s: SimpleNamespace) -> list[str]:
    """``rotate_part`` de test : change le ``Placement`` de la pièce et de sa pièce usinée ; la
    liste renvoyée reçoit les avertissements écrits dans la vue rapport."""
    s.part.Placement = "avant"
    s.machined.Placement = "avant"
    written: list[str] = []

    def rotate(part: Any, turn: Any, session: Any = None) -> bool:
        part.Placement = "apres"
        return True

    monkeypatch.setattr(module, "rotate_part", rotate)
    monkeypatch.setattr(module, "App", SimpleNamespace(Placement=lambda value: value))
    monkeypatch.setattr(module, "report_warning", written.append)
    return written


def test_rotation_qui_defait_un_assemblage_annulee(
    module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    s = scene(module, monkeypatch)
    rotating(module, monkeypatch, s)
    s.first.impossible = True
    assert module.rotate_checked(s.part, "X", None, Chooser(False)) is False
    assert s.part.Placement == "avant" and s.machined.Placement == "avant"
    assert s.document.removed == []


def test_rotation_qui_defait_un_assemblage_supprime(
    module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    s = scene(module, monkeypatch)
    written = rotating(module, monkeypatch, s)
    s.first.impossible = True
    assert module.rotate_checked(s.part, "X", None, Chooser(True)) is True
    assert s.part.Placement == "apres"  # rotation gardée
    assert s.document.removed == ["Aronde"]
    assert len(written) == 1 and "« Aronde »" in written[0]


def test_rotation_en_creation_ou_sans_choix_n_essaie_rien(
    module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    s = scene(module, monkeypatch)
    rotating(module, monkeypatch, s)
    s.first.impossible = True
    choose = Chooser(False)
    assert module.rotate_checked(s.part, "X", object(), choose) is True  # création : accrochage
    assert module.rotate_checked(s.part, "X", None, None) is True  # script : B7 d'origine
    assert choose.asked == [] and s.document.removed == []


# --- Création d'un assemblage : essai avant le premier recalcul --------------------------------


def test_la_commande_essaie_l_assemblage_avant_son_premier_recalcul() -> None:
    """Un assemblage impossible ne doit jamais être recalculé (trace Python de FreeCAD) : la
    commande passe ``feasible_joint`` à la fabrique, qui l'appelle avant ``recompute``."""
    command = source(GUI / "commands" / "joints.py")
    assert "FACTORY(host, guest, check=feasible_joint)" in command
    api_text = source(ROOT / "freecad" / "menuiserie" / "_api" / "joints.py")
    body = api_text[api_text.index("def _make_joint") : api_text.index("def _shown_and_recomputed")]
    assert body.index("check(joint)") < body.index("_shown_and_recomputed(joint)")


def test_essai_de_l_assemblage_avec_inversion_des_roles(monkeypatch: pytest.MonkeyPatch) -> None:
    with simulated_freecad(monkeypatch):
        from freecad.menuiserie.features.joints import feasible

        plans: list[tuple[str, str]] = []

        def plan_for(joint: Any) -> None:
            plans.append((joint.HostPart, joint.GuestPart))
            if joint.HostPart != "B":
                raise ValueError("impossible")

        monkeypatch.setattr(feasible, "plan_for", plan_for)
        monkeypatch.setattr(feasible, "joint_label", lambda joint: "inversé")
        joint = SimpleNamespace(HostPart="A", GuestPart="B", Label="")
        assert feasible.feasible_joint(joint) is joint
        assert (joint.HostPart, joint.Label) == ("B", "inversé")  # rôles inversés
        impossible = SimpleNamespace(HostPart="A", GuestPart="C", Label="")
        with pytest.raises(ValueError, match="impossible"):
            feasible.feasible_joint(impossible)
        assert (impossible.HostPart, impossible.GuestPart) == ("A", "C")  # rôles d'origine


# --- Suppression d'une pièce usinée qui porte des assemblages ---------------------------------


class RemovalChooser:
    """Fonction de choix de la suppression : garde (pièce, libellés) reçus, répond ``answer``."""

    def __init__(self, answer: bool) -> None:
        self.answer = answer
        self.asked: list[tuple[str, list[str]]] = []

    def __call__(self, part: str, labels: Any) -> bool:
        self.asked.append((part, list(labels)))
        return self.answer


def doomed(module: ModuleType, s: SimpleNamespace, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """``MV`` porte ses deux assemblages ; la suppression de la dernière pièce usinée détruit
    l'objet. Renvoie les appels à ``show_blank``."""
    s.machined.Label, s.machined.Document = "Pièce (usinée)", s.document
    s.machined.Base = SimpleNamespace(Name="V", PropertiesList=[])
    s.members = []
    shown: list[str] = []
    monkeypatch.setattr(module, "remove_members", lambda blanks: s.members.extend(blanks))
    monkeypatch.setattr(module, "show_blank", lambda blank: shown.append(blank.Name))

    def remove(machined: Any) -> None:
        s.removed_parts.append(machined.Name)
        s.document.destroyed.add(machined.Name)

    monkeypatch.setattr(module, "remove_machined_part", remove)
    return shown


def test_suppression_sans_assemblage_est_normale(
    module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    s = scene(module, monkeypatch)
    shown = doomed(module, s, monkeypatch)
    s.machined.Joints = []
    choose = RemovalChooser(True)
    assert module.delete_machined_part(s.machined, choose) is True  # FreeCAD supprime
    assert choose.asked == [] and s.document.removed == [] and shown == ["V"]


def test_annuler_la_suppression_ne_change_rien(
    module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    s = scene(module, monkeypatch)
    shown = doomed(module, s, monkeypatch)
    choose = RemovalChooser(False)
    assert module.delete_machined_part(s.machined, choose) is False
    assert choose.asked == [("« Pièce (usinée) »", ["« Aronde »", "« Tourillons »"])]
    assert s.document.removed == [] and s.removed_parts == [] and shown == []


def test_supprimer_les_assemblages_puis_la_piece_sans_double_suppression(
    module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    s = scene(module, monkeypatch)
    doomed(module, s, monkeypatch)
    assert module.delete_machined_part(s.machined, RemovalChooser(True)) is False
    assert s.document.removed == ["Aronde", "Tourillons", "V"]  # assemblages, puis la brute
    assert s.removed_parts == ["MV", "MJ"]  # une fois chacune : pas de double suppression
    assert s.document.removed[-1] == "V" and s.document.removed.count("V") == 1  # puis la brute
    assert s.members == []  # pas membre d'un ensemble


def test_brute_membre_d_un_ensemble_en_est_retiree_avant(
    module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    s = scene(module, monkeypatch)
    doomed(module, s, monkeypatch)
    s.machined.Base.PropertiesList = ["Furniture", "FurnitureBindings", "PositionMode"]
    monkeypatch.setattr(module, "has_member_properties", lambda blank: True)
    assert module.delete_machined_part(s.machined, RemovalChooser(True)) is False
    assert s.members == [s.machined.Base]
    assert s.document.removed[-1] == "V"


def test_piece_non_retrouvee_par_ses_assemblages_est_retiree(
    module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    s = scene(module, monkeypatch)
    doomed(module, s, monkeypatch)
    monkeypatch.setattr(module, "machined_part_of", lambda part: None)
    assert module.delete_machined_part(s.machined, RemovalChooser(True)) is False
    assert s.removed_parts == ["MV"]


def test_la_fenetre_de_suppression_a_ses_textes(joint_choice_gui: ModuleType) -> None:
    assert joint_choice_gui.ask_removal("« P »", ["« A »"]) is True
    box = FakeMessageBox.last
    assert box.title == "Menuiserie : assemblage lié"
    assert box.buttons == {
        FakeMessageBox.RejectRole: "Annuler",
        FakeMessageBox.DestructiveRole: "Supprimer la pièce et l'assemblage",
    }
    assert box.default == box.escape == FakeMessageBox.RejectRole
    assert joint_choice_gui.ask_removal("« P »", ["« A »", "« B »"]) is True
    box = FakeMessageBox.last
    assert box.title == "Menuiserie : assemblages liés"
    assert box.buttons[FakeMessageBox.DestructiveRole] == "Supprimer la pièce et les assemblages"
    assert "assemblages :" in box.text


def test_la_suppression_d_une_piece_usinee_passe_par_la_fenetre() -> None:
    """Le fournisseur de vue branche la fenêtre sur la suppression de la pièce usinée."""
    provider = source(GUI / "view_providers" / "machined_part.py")
    assert "vobj.Object, joint_choice.choose_removal, selected_with_contents()" in provider


def test_fenetre_de_suppression_texte_singulier_et_pluriel(
    joint_choice_gui: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    one = joint_choice_gui.removal_message_for("« P (usinée) »", ["« Aronde »"])
    many = joint_choice_gui.removal_message_for("« P (usinée) »", ["« A »", "« B »"])
    calls: list[tuple[str, list[str]]] = []
    monkeypatch.setattr(
        joint_choice_gui, "part_chooser", lambda p, labels: calls.append((p, list(labels)))
    )
    assert joint_choice_gui.choose_removal("« P »", ["« A »"]) is False
    assert one.startswith("La pièce usinée « P (usinée) » porte encore l'assemblage « Aronde ».")
    assert "Annuler garde tout. Supprimer retire la pièce et ses assemblages." in one
    assert "porte encore 2 assemblages :\n- « A »\n- « B »" in many
    assert "Supprimer retire la pièce" in many
    assert calls == [("« P »", ["« A »"])]  # le choix est lu à l'appel
