"""GUI command for defining and displaying cutting tools."""

import FreeCAD as App
import FreeCADGui as Gui
import Part

from sprint_r12_cam.geometry import face_frame
from sprint_r12_cam.tools import ToolDefinition

try:
    from PySide import QtWidgets
except ImportError:
    from PySide import QtGui as QtWidgets


FACES = ("BASE", "TOP", "FRONT", "BACK", "LEFT", "RIGHT")


def _dimension(panel, property_name):
    value = getattr(panel, property_name)
    return float(value.Value if hasattr(value, "Value") else value)


class ToolDefinitionDialog(QtWidgets.QDialog):
    def __init__(self, panel, parent=None):
        super().__init__(parent)
        self.panel = panel
        self.length = _dimension(panel, "PanelLength")
        self.height = _dimension(panel, "PanelHeight")
        self.thickness = _dimension(panel, "PanelThickness")
        self.setWindowTitle("Sprint R12 - Definizione utensile")
        self.setMinimumWidth(370)

        self.number = QtWidgets.QSpinBox()
        self.number.setRange(1, 9999)
        self.number.setValue(168)
        self.diameter = self._dimension_field()
        self.cutting_length = self._dimension_field()
        self.description = QtWidgets.QLineEdit()
        self.description.setPlaceholderText("Descrizione utensile (facoltativa)")
        self.kind = QtWidgets.QComboBox()
        self.kind.addItems(["Fresa", "Utensile generico"])

        self.face = QtWidgets.QComboBox()
        self.face.addItems(FACES)
        self.face.setCurrentText("TOP")
        self.x = self._coordinate(50.0)
        self.y = self._coordinate(50.0)
        self.z = self._coordinate(self.thickness)
        self.face.currentTextChanged.connect(self._update_bounds)
        self._update_bounds(self.face.currentText())

        form = QtWidgets.QFormLayout()
        form.addRow("Numero utensile", self.number)
        form.addRow("Tipo", self.kind)
        form.addRow("Diametro (mm)", self.diameter)
        form.addRow("Lunghezza tagliente (mm)", self.cutting_length)
        form.addRow("Faccia di riferimento", self.face)
        form.addRow("Punto iniziale X (mm)", self.x)
        form.addRow("Punto iniziale Y (mm)", self.y)
        form.addRow("Punto iniziale Z (mm)", self.z)
        form.addRow("Descrizione", self.description)

        note = QtWidgets.QLabel(
            "X = lunghezza pannello, Y = altezza, Z = spessore. "
            "Il punto iniziale è la posizione della punta utensile sulla "
            "faccia selezionata. Le coordinate sono riferite al pannello, "
            "non allo zero macchina."
        )
        note.setWordWrap(True)

        buttons = QtWidgets.QDialogButtonBox
        if hasattr(buttons, "Ok"):
            ok, cancel = buttons.Ok, buttons.Cancel
        else:
            ok, cancel = buttons.StandardButton.Ok, buttons.StandardButton.Cancel
        box = buttons(ok | cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)

        layout = QtWidgets.QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(note)
        layout.addWidget(box)

    @staticmethod
    def _dimension_field():
        field = QtWidgets.QDoubleSpinBox()
        field.setRange(0.0, 1000.0)
        field.setDecimals(2)
        field.setSuffix(" mm")
        field.setSpecialValueText("Inserire misura")
        field.setValue(0.0)
        return field

    @staticmethod
    def _coordinate(default):
        field = QtWidgets.QDoubleSpinBox()
        field.setRange(0.0, 100000.0)
        field.setDecimals(2)
        field.setSingleStep(5.0)
        field.setSuffix(" mm")
        field.setValue(default)
        return field

    def _set_axis(self, field, maximum, fixed=None):
        field.setRange(0.0, maximum)
        field.setEnabled(fixed is None)
        if fixed is not None:
            field.setValue(fixed)

    def _update_bounds(self, face):
        if face == "BASE":
            self._set_axis(self.x, self.length)
            self._set_axis(self.y, self.height)
            self._set_axis(self.z, self.thickness, 0.0)
        elif face == "TOP":
            self._set_axis(self.x, self.length)
            self._set_axis(self.y, self.height)
            self._set_axis(self.z, self.thickness, self.thickness)
        elif face == "FRONT":
            self._set_axis(self.x, self.length)
            self._set_axis(self.y, self.height, 0.0)
            self._set_axis(self.z, self.thickness)
        elif face == "BACK":
            self._set_axis(self.x, self.length)
            self._set_axis(self.y, self.height, self.height)
            self._set_axis(self.z, self.thickness)
        elif face == "LEFT":
            self._set_axis(self.x, self.length, 0.0)
            self._set_axis(self.y, self.height)
            self._set_axis(self.z, self.thickness)
        elif face == "RIGHT":
            self._set_axis(self.x, self.length, self.length)
            self._set_axis(self.y, self.height)
            self._set_axis(self.z, self.thickness)


class CreateToolCommand:
    def GetResources(self):
        return {
            "MenuText": "Definisci utensile",
            "ToolTip": "Registra utensile, geometria e punto iniziale XYZ sul pannello",
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        doc = App.ActiveDocument
        panel = next(
            (
                obj for obj in Gui.Selection.getSelection()
                if hasattr(obj, "PanelLength")
                and hasattr(obj, "PanelHeight")
                and hasattr(obj, "PanelThickness")
            ),
            None,
        )
        if panel is None:
            panel = doc.getObject("SprintR12Panel")
        if panel is None:
            QtWidgets.QMessageBox.warning(
                Gui.getMainWindow(), "Sprint R12 CAM",
                "Creare prima il setup pannello: il punto iniziale dell'utensile "
                "è riferito a una sua faccia.",
            )
            return

        dialog = ToolDefinitionDialog(panel, Gui.getMainWindow())
        result = dialog.exec() if hasattr(dialog, "exec") else dialog.exec_()
        accepted = (
            QtWidgets.QDialog.Accepted
            if hasattr(QtWidgets.QDialog, "Accepted")
            else QtWidgets.QDialog.DialogCode.Accepted
        )
        if result != accepted:
            return

        try:
            definition = ToolDefinition(
                number=dialog.number.value(),
                diameter=dialog.diameter.value(),
                cutting_length=dialog.cutting_length.value(),
                description=dialog.description.text().strip(),
                kind=dialog.kind.currentText(),
            )
            face = dialog.face.currentText()
            frame = face_frame(panel, face)
            tip = (dialog.x.value(), dialog.y.value(), dialog.z.value())
            delta = tuple(tip[i] - frame.origin[i] for i in range(3))
            u = sum(delta[i] * frame.u_axis[i] for i in range(3))
            v = sum(delta[i] * frame.v_axis[i] for i in range(3))
            # Validate the XYZ point against the selected face frame.
            expected = frame.point(u, v, 0.0)
            if any(abs(expected[i] - tip[i]) > 0.01 for i in range(3)):
                raise ValueError("Il punto XYZ non appartiene alla faccia selezionata.")
            direction = App.Vector(*(-value for value in frame.normal))
            base = App.Vector(*(
                tip[index] + frame.normal[index] * definition.cutting_length
                for index in range(3)
            ))
            shape = Part.makeCylinder(
                definition.diameter / 2.0,
                definition.cutting_length,
                base,
                direction,
            )
        except (TypeError, ValueError) as exc:
            QtWidgets.QMessageBox.warning(
                Gui.getMainWindow(), "Sprint R12 CAM", str(exc)
            )
            return

        group = doc.getObject("SprintR12Tools")
        if group is None:
            group = doc.addObject("App::DocumentObjectGroup", "SprintR12Tools")
            group.Label = "Utensili Sprint R12"

        existing = next(
            (
                obj for obj in group.Group
                if hasattr(obj, "ToolNumber")
                and obj.ToolNumber == definition.number
            ),
            None,
        )
        if existing is not None:
            if not hasattr(existing, "ReferenceFace"):
                obj = existing
                properties = (
                    ("Part::PropertyPartShape", "Shape", "Base", "Geometria 3D utensile"),
                    ("App::PropertyLink", "Panel", "Riferimento", "Pannello di riferimento"),
                    ("App::PropertyString", "ReferenceFace", "Riferimento", "Faccia del punto iniziale"),
                    ("App::PropertyLength", "ReferenceU", "Riferimento", "Coordinata U locale"),
                    ("App::PropertyLength", "ReferenceV", "Riferimento", "Coordinata V locale"),
                    ("App::PropertyLength", "ReferenceX", "Riferimento", "Coordinata X globale sul pannello"),
                    ("App::PropertyLength", "ReferenceY", "Riferimento", "Coordinata Y globale sul pannello"),
                    ("App::PropertyLength", "ReferenceZ", "Riferimento", "Coordinata Z globale sul pannello"),
                    ("App::PropertyVector", "ReferencePoint", "Riferimento", "Punto iniziale globale della punta utensile"),
                )
                for prop_type, prop_name, group_name, description in properties:
                    if not hasattr(obj, prop_name):
                        obj.addProperty(prop_type, prop_name, group_name, description)
                obj.Shape = shape
                obj.Panel = panel
                obj.ReferenceFace = face
                obj.ReferenceU = u
                obj.ReferenceV = v
                obj.ReferenceX, obj.ReferenceY, obj.ReferenceZ = tip
                obj.ReferencePoint = App.Vector(*tip)
                obj.ViewObject.ShapeColor = (0.85, 0.65, 0.15)
                obj.ViewObject.LineColor = (0.2, 0.15, 0.05)
                obj.ViewObject.DisplayMode = "Flat Lines"
                obj.ViewObject.LineWidth = 1.5
                doc.recompute()
                obj.ViewObject.Visibility = True
                Gui.Selection.clearSelection()
                Gui.Selection.addSelection(obj)
                Gui.activeDocument().activeView().fitAll()
                return
            QtWidgets.QMessageBox.warning(
                Gui.getMainWindow(),
                "Sprint R12 CAM",
                "Esiste già un utensile con questo numero.",
            )
            return

        obj = doc.addObject("Part::Feature", "SprintR12Tool")
        obj.Label = "Utensile {} - {}".format(definition.number, definition.kind)
        obj.Shape = shape
        obj.addProperty("App::PropertyInteger", "ToolNumber", "Utensile", "Numero utensile macchina")
        obj.addProperty("App::PropertyString", "ToolKind", "Utensile", "Tipologia dichiarata")
        obj.addProperty("App::PropertyLength", "Diameter", "Utensile", "Diametro effettivo")
        obj.addProperty("App::PropertyLength", "CuttingLength", "Utensile", "Lunghezza tagliente effettiva")
        obj.addProperty("App::PropertyString", "Description", "Utensile", "Descrizione")
        obj.addProperty("App::PropertyLink", "Panel", "Riferimento", "Pannello di riferimento")
        obj.addProperty("App::PropertyString", "ReferenceFace", "Riferimento", "Faccia del punto iniziale")
        obj.addProperty("App::PropertyLength", "ReferenceU", "Riferimento", "Coordinata U locale")
        obj.addProperty("App::PropertyLength", "ReferenceV", "Riferimento", "Coordinata V locale")
        obj.addProperty("App::PropertyLength", "ReferenceX", "Riferimento", "Coordinata X globale sul pannello")
        obj.addProperty("App::PropertyLength", "ReferenceY", "Riferimento", "Coordinata Y globale sul pannello")
        obj.addProperty("App::PropertyLength", "ReferenceZ", "Riferimento", "Coordinata Z globale sul pannello")
        obj.addProperty("App::PropertyVector", "ReferencePoint", "Riferimento", "Punto iniziale globale della punta utensile")
        obj.ToolNumber = definition.number
        obj.ToolKind = definition.kind
        obj.Diameter = definition.diameter
        obj.CuttingLength = definition.cutting_length
        obj.Description = definition.description
        obj.Panel = panel
        obj.ReferenceFace = face
        obj.ReferenceU = u
        obj.ReferenceV = v
        obj.ReferenceX, obj.ReferenceY, obj.ReferenceZ = tip
        obj.ReferencePoint = App.Vector(*tip)
        obj.ViewObject.ShapeColor = (0.85, 0.65, 0.15)
        obj.ViewObject.LineColor = (0.2, 0.15, 0.05)
        obj.ViewObject.DisplayMode = "Flat Lines"
        obj.ViewObject.LineWidth = 1.5
        group.addObject(obj)
        doc.recompute()
        obj.ViewObject.Visibility = True
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(obj)
        Gui.activeDocument().activeView().fitAll()
