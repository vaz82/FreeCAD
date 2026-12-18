"""GUI command for defining cutting tools without assuming machine data."""

import FreeCAD as App
import FreeCADGui as Gui

from sprint_r12_cam.tools import ToolDefinition

try:
    from PySide import QtWidgets
except ImportError:
    from PySide import QtGui as QtWidgets


class ToolDefinitionDialog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Sprint R12 - Definizione utensile")
        self.setMinimumWidth(340)

        self.number = QtWidgets.QSpinBox()
        self.number.setRange(1, 9999)
        self.number.setValue(168)

        self.diameter = self._dimension()
        self.cutting_length = self._dimension()
        self.description = QtWidgets.QLineEdit()
        self.description.setPlaceholderText("Descrizione utensile (facoltativa)")
        self.kind = QtWidgets.QComboBox()
        self.kind.addItems(["Fresa", "Utensile generico"])

        form = QtWidgets.QFormLayout()
        form.addRow("Numero utensile", self.number)
        form.addRow("Tipo", self.kind)
        form.addRow("Diametro (mm)", self.diameter)
        form.addRow("Lunghezza tagliente (mm)", self.cutting_length)
        form.addRow("Descrizione", self.description)

        note = QtWidgets.QLabel(
            "Inserire le misure effettive dell'utensile. "
            "Non vengono assegnati diametri o lunghezze predefiniti."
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
    def _dimension():
        field = QtWidgets.QDoubleSpinBox()
        field.setRange(0.0, 1000.0)
        field.setDecimals(2)
        field.setSuffix(" mm")
        field.setSpecialValueText("Inserire misura")
        field.setValue(0.0)
        return field


class CreateToolCommand:
    def GetResources(self):
        return {
            "MenuText": "Definisci utensile",
            "ToolTip": "Registra numero e geometria reale di un utensile",
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        dialog = ToolDefinitionDialog(Gui.getMainWindow())
        result = dialog.exec() if hasattr(dialog, "exec") else dialog.exec_()
        if hasattr(QtWidgets.QDialog, "Accepted"):
            accepted = QtWidgets.QDialog.Accepted
        else:
            accepted = QtWidgets.QDialog.DialogCode.Accepted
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
        except ValueError as exc:
            QtWidgets.QMessageBox.warning(
                Gui.getMainWindow(), "Sprint R12 CAM", str(exc)
            )
            return

        doc = App.ActiveDocument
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
            QtWidgets.QMessageBox.warning(
                Gui.getMainWindow(),
                "Sprint R12 CAM",
                "Esiste già un utensile con questo numero. Modificare o rimuovere quello esistente.",
            )
            return

        obj = doc.addObject("App::FeaturePython", "SprintR12Tool")
        obj.Label = "Utensile {} - {}".format(definition.number, definition.kind)
        obj.addProperty("App::PropertyInteger", "ToolNumber", "Utensile", "Numero utensile macchina")
        obj.addProperty("App::PropertyString", "ToolKind", "Utensile", "Tipologia dichiarata")
        obj.addProperty("App::PropertyLength", "Diameter", "Utensile", "Diametro effettivo")
        obj.addProperty("App::PropertyLength", "CuttingLength", "Utensile", "Lunghezza tagliente effettiva")
        obj.addProperty("App::PropertyString", "Description", "Utensile", "Descrizione")
        obj.ToolNumber = definition.number
        obj.ToolKind = definition.kind
        obj.Diameter = definition.diameter
        obj.CuttingLength = definition.cutting_length
        obj.Description = definition.description
        group.addObject(obj)
        doc.recompute()
