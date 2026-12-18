"""GUI command for creating a Sprint R12 rectangular panel setup."""

import FreeCAD as App
import FreeCADGui as Gui
import Part

try:
    from PySide import QtCore, QtWidgets
except ImportError:
    from PySide import QtCore
    from PySide import QtGui as QtWidgets


class PanelSetupDialog(QtWidgets.QDialog):
    """Collect panel dimensions in millimetres."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Sprint R12 - Setup pannello")
        self.setMinimumWidth(340)

        self.length = self._dimension(500.0)
        self.height = self._dimension(1250.0)
        self.thickness = self._dimension(54.0)
        self.material = QtWidgets.QLineEdit()
        self.material.setPlaceholderText("Es. MDF, multistrato, massello")

        form = QtWidgets.QFormLayout()
        form.addRow("Lunghezza X (mm)", self.length)
        form.addRow("Altezza Y (mm)", self.height)
        form.addRow("Spessore Z (mm)", self.thickness)
        form.addRow("Materiale", self.material)

        note = QtWidgets.QLabel(
            "Origine: angolo inferiore sinistro della faccia BASE. "
            "Il setup crea solo il grezzo 3D: non genera programmi macchina."
        )
        note.setWordWrap(True)

        button_box = QtWidgets.QDialogButtonBox
        if hasattr(button_box, "Ok"):
            ok_button = button_box.Ok
            cancel_button = button_box.Cancel
        else:
            ok_button = button_box.StandardButton.Ok
            cancel_button = button_box.StandardButton.Cancel
        buttons = button_box(ok_button | cancel_button)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QtWidgets.QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(note)
        layout.addWidget(buttons)

    @staticmethod
    def _dimension(default):
        field = QtWidgets.QDoubleSpinBox()
        field.setRange(0.1, 100000.0)
        field.setDecimals(2)
        field.setSingleStep(10.0)
        field.setSuffix(" mm")
        field.setValue(default)
        return field


class PanelStockProxy:
    """Keep the stock solid synchronized with its editable dimensions."""

    def __init__(self, obj):
        obj.Proxy = self

    def execute(self, obj):
        obj.Shape = Part.makeBox(
            obj.PanelLength.Value,
            obj.PanelHeight.Value,
            obj.PanelThickness.Value,
        )

    def __getstate__(self):
        return None

    def __setstate__(self, state):
        pass


class CreateSetupCommand:
    """Create a parametric rectangular stock object."""

    def GetResources(self):
        return {
            "MenuText": "Crea setup pannello",
            "ToolTip": "Definisce dimensioni e grezzo della Uniteam Sprint R12",
        }

    def IsActive(self):
        return True

    def Activated(self):
        dialog = PanelSetupDialog(Gui.getMainWindow())
        result = dialog.exec() if hasattr(dialog, "exec") else dialog.exec_()
        if hasattr(QtWidgets.QDialog, "Accepted"):
            accepted = QtWidgets.QDialog.Accepted
        else:
            accepted = QtWidgets.QDialog.DialogCode.Accepted
        if result != accepted:
            return

        length = dialog.length.value()
        height = dialog.height.value()
        thickness = dialog.thickness.value()
        material = dialog.material.text().strip()

        doc = App.ActiveDocument or App.newDocument("SprintR12")
        obj = doc.addObject("Part::FeaturePython", "SprintR12Panel")
        obj.Label = "Pannello grezzo (Sprint R12)"

        obj.addProperty("App::PropertyLength", "PanelLength", "Sprint R12", "Lunghezza lungo X")
        obj.addProperty("App::PropertyLength", "PanelHeight", "Sprint R12", "Altezza lungo Y")
        obj.addProperty("App::PropertyLength", "PanelThickness", "Sprint R12", "Spessore lungo Z")
        obj.addProperty("App::PropertyString", "Material", "Sprint R12", "Materiale dichiarato")
        obj.PanelLength = length
        obj.PanelHeight = height
        obj.PanelThickness = thickness
        obj.Material = material
        PanelStockProxy(obj)

        doc.recompute()
        Gui.activeDocument().activeView().viewAxonometric()
        Gui.activeDocument().activeView().fitAll()
