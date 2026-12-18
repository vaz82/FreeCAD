"""GUI command for creating a visual line-operation preview."""

import FreeCAD as App
import FreeCADGui as Gui
import Part

try:
    from PySide import QtWidgets
except ImportError:
    from PySide import QtGui as QtWidgets


FACES = ("BASE", "TOP", "FRONT", "BACK", "LEFT", "RIGHT")


class LineOperationDialog(QtWidgets.QDialog):
    def __init__(self, panel, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Sprint R12 - Operazione linea")
        self.setMinimumWidth(360)
        self.panel = panel

        self.face = QtWidgets.QComboBox()
        self.face.addItems(FACES)
        self.u1 = self._number(50.0)
        self.v1 = self._number(50.0)
        self.u2 = self._number(150.0)
        self.v2 = self._number(50.0)
        self.depth = self._number(5.0)
        self.tool = QtWidgets.QSpinBox()
        self.tool.setRange(1, 9999)
        self.tool.setValue(168)

        form = QtWidgets.QFormLayout()
        form.addRow("Faccia", self.face)
        form.addRow("Punto iniziale U (mm)", self.u1)
        form.addRow("Punto iniziale V (mm)", self.v1)
        form.addRow("Punto finale U (mm)", self.u2)
        form.addRow("Punto finale V (mm)", self.v2)
        form.addRow("Profondità (mm)", self.depth)
        form.addRow("Numero utensile", self.tool)

        self.bounds = QtWidgets.QLabel()
        self.bounds.setWordWrap(True)
        self.face.currentTextChanged.connect(self._update_bounds)
        self._update_bounds(self.face.currentText())

        note = QtWidgets.QLabel(
            "Crea una linea di anteprima e registra i parametri. "
            "Non esegue fresatura e non genera codice TPA."
        )
        note.setWordWrap(True)

        buttons = QtWidgets.QDialogButtonBox
        if hasattr(buttons, "Ok"):
            ok, cancel = buttons.Ok, buttons.Cancel
        else:
            ok, cancel = buttons.StandardButton.Ok, buttons.StandardButton.Cancel
        button_box = buttons(ok | cancel)
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)

        layout = QtWidgets.QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.bounds)
        layout.addWidget(note)
        layout.addWidget(button_box)

    @staticmethod
    def _number(default):
        field = QtWidgets.QDoubleSpinBox()
        field.setRange(0.0, 100000.0)
        field.setDecimals(2)
        field.setSingleStep(5.0)
        field.setSuffix(" mm")
        field.setValue(default)
        return field

    def _update_bounds(self, face):
        length = self.panel.PanelLength.Value
        height = self.panel.PanelHeight.Value
        thickness = self.panel.PanelThickness.Value
        if face in ("BASE", "TOP"):
            u_max, v_max = length, height
        elif face in ("FRONT", "BACK"):
            u_max, v_max = length, thickness
        else:
            u_max, v_max = height, thickness

        for field in (self.u1, self.u2):
            field.setRange(0.0, u_max)
        for field in (self.v1, self.v2):
            field.setRange(0.0, v_max)
        self.bounds.setText(
            "Campo valido: U 0–{:.2f} mm, V 0–{:.2f} mm".format(u_max, v_max)
        )


class CreateLineCommand:
    def GetResources(self):
        return {
            "MenuText": "Crea operazione linea",
            "ToolTip": "Definisce una linea su una delle sei facce del pannello",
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
                Gui.getMainWindow(),
                "Sprint R12 CAM",
                "Selezionare o creare prima un setup pannello.",
            )
            return

        dialog = LineOperationDialog(panel, Gui.getMainWindow())
        result = dialog.exec() if hasattr(dialog, "exec") else dialog.exec_()
        if hasattr(QtWidgets.QDialog, "Accepted"):
            accepted = QtWidgets.QDialog.Accepted
        else:
            accepted = QtWidgets.QDialog.DialogCode.Accepted
        if result != accepted:
            return

        face = dialog.face.currentText()
        u1, v1 = dialog.u1.value(), dialog.v1.value()
        u2, v2 = dialog.u2.value(), dialog.v2.value()
        if abs(u1 - u2) < 1e-9 and abs(v1 - v2) < 1e-9:
            QtWidgets.QMessageBox.warning(
                Gui.getMainWindow(), "Sprint R12 CAM", "La linea deve avere lunghezza maggiore di zero."
            )
            return

        length = panel.PanelLength.Value
        height = panel.PanelHeight.Value
        thickness = panel.PanelThickness.Value
        offset = 0.5

        if face == "BASE":
            start, end = App.Vector(u1, v1, -offset), App.Vector(u2, v2, -offset)
        elif face == "TOP":
            start, end = App.Vector(u1, v1, thickness + offset), App.Vector(u2, v2, thickness + offset)
        elif face == "FRONT":
            start, end = App.Vector(u1, -offset, v1), App.Vector(u2, -offset, v2)
        elif face == "BACK":
            start, end = App.Vector(u1, height + offset, v1), App.Vector(u2, height + offset, v2)
        elif face == "LEFT":
            start, end = App.Vector(-offset, u1, v1), App.Vector(-offset, u2, v2)
        else:
            start, end = App.Vector(length + offset, u1, v1), App.Vector(length + offset, u2, v2)

        obj = doc.addObject("Part::Feature", "SprintR12Line")
        obj.Label = "Linea - {} - utensile {}".format(face, dialog.tool.value())
        obj.Shape = Part.makeLine(start, end)
        obj.addProperty("App::PropertyString", "Face", "Sprint R12", "Faccia di lavorazione")
        obj.addProperty("App::PropertyLength", "Depth", "Sprint R12", "Profondità richiesta")
        obj.addProperty("App::PropertyInteger", "ToolNumber", "Sprint R12", "Numero utensile")
        obj.addProperty("App::PropertyVector", "StartPoint", "Sprint R12", "Punto iniziale globale")
        obj.addProperty("App::PropertyVector", "EndPoint", "Sprint R12", "Punto finale globale")
        obj.Face = face
        obj.Depth = dialog.depth.value()
        obj.ToolNumber = dialog.tool.value()
        obj.StartPoint = start
        obj.EndPoint = end
        obj.ViewObject.LineColor = (1.0, 0.0, 0.0)
        obj.ViewObject.LineWidth = 3.0

        doc.recompute()
        Gui.activeDocument().activeView().fitAll()
