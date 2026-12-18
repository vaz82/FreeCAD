"""GUI command for creating a validated line-operation preview."""

import FreeCAD as App
import FreeCADGui as Gui
import Part

from sprint_r12_cam.geometry import face_frame
from sprint_r12_cam.operations.line import LineOperation, Point2D

try:
    from PySide import QtWidgets
except ImportError:
    from PySide import QtGui as QtWidgets


FACES = ("BASE", "TOP", "FRONT", "BACK", "LEFT", "RIGHT")


class LineOperationDialog(QtWidgets.QDialog):
    def __init__(self, panel, tools, parent=None):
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
        self.tools = list(tools)
        self.tool = QtWidgets.QComboBox()
        for tool in self.tools:
            self.tool.addItem(
                "#{} - {} Ø{:.2f} mm".format(
                    tool.ToolNumber, tool.ToolKind, tool.Diameter.Value
                )
            )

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
            "La profondità viene limitata allo spessore disponibile del pannello. "
            "Non genera codice TPA."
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
        frame = face_frame(self.panel, face)
        for field in (self.u1, self.u2):
            field.setRange(0.0, frame.u_max)
        for field in (self.v1, self.v2):
            field.setRange(0.0, frame.v_max)
        self.depth.setRange(0.01, frame.normal_depth_max)
        self.bounds.setText(
            "Campo valido: U 0–{:.2f} mm, V 0–{:.2f} mm. "
            "Profondità massima: {:.2f} mm.".format(
                frame.u_max, frame.v_max, frame.normal_depth_max
            )
        )


class LinePreviewProxy:
    """Rebuild the visual trace whenever its panel or parameters change."""

    def __init__(self, obj):
        obj.Proxy = self

    def execute(self, obj):
        try:
            if obj.Tool is None:
                raise ValueError("Nessun utensile associato all'operazione")
            operation = LineOperation(
                face=obj.Face,
                start=Point2D(obj.UStart.Value, obj.VStart.Value),
                end=Point2D(obj.UEnd.Value, obj.VEnd.Value),
                depth=obj.Depth.Value,
                tool_number=obj.Tool.ToolNumber,
            )
            if operation.depth > obj.Tool.CuttingLength.Value:
                raise ValueError("Profondità superiore alla lunghezza tagliente dell'utensile")
            obj.ToolNumber = obj.Tool.ToolNumber
            start_xyz, end_xyz = operation.global_points(obj.Panel, offset=0.5)
            obj.Shape = Part.makeLine(App.Vector(*start_xyz), App.Vector(*end_xyz))
            obj.ValidationStatus = "Geometria valida"
        except (AttributeError, TypeError, ValueError) as exc:
                obj.Shape = Part.Shape()
            obj.ValidationStatus = "Non valida: {}".format(exc)

    def __getstate__(self):
        return None

    def __setstate__(self, state):
        pass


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

        tools = [
            obj for obj in doc.Objects
            if hasattr(obj, "ToolNumber")
            and hasattr(obj, "Diameter")
            and hasattr(obj, "CuttingLength")
        ]
        if not tools:
            QtWidgets.QMessageBox.warning(
                Gui.getMainWindow(),
                "Sprint R12 CAM",
                "Definire prima almeno un utensile con il comando 'Definisci utensile'.",
            )
            return

        dialog = LineOperationDialog(panel, tools, Gui.getMainWindow())
        result = dialog.exec() if hasattr(dialog, "exec") else dialog.exec_()
        if hasattr(QtWidgets.QDialog, "Accepted"):
            accepted = QtWidgets.QDialog.Accepted
        else:
            accepted = QtWidgets.QDialog.DialogCode.Accepted
        if result != accepted:
            return

        tool = tools[dialog.tool.currentIndex()]
        operation = LineOperation(
            face=dialog.face.currentText(),
            start=Point2D(dialog.u1.value(), dialog.v1.value()),
            end=Point2D(dialog.u2.value(), dialog.v2.value()),
            depth=dialog.depth.value(),
            tool_number=tool.ToolNumber,
        )
        tool = dialog.tools[dialog.tool.currentIndex()]
        try:
            start_xyz, end_xyz = operation.global_points(panel, offset=0.5)
            if operation.depth > tool.CuttingLength.Value:
                raise ValueError(
                    "La profondità supera la lunghezza tagliente dell'utensile "
                    "({:.2f} mm).".format(tool.CuttingLength.Value)
                )
        except ValueError as exc:
            QtWidgets.QMessageBox.warning(
                Gui.getMainWindow(), "Sprint R12 CAM", str(exc)
            )
            return

        obj = doc.addObject("Part::FeaturePython", "SprintR12Line")
        obj.Label = "Linea - {} - utensile {}".format(
            operation.face, operation.tool_number
        )
        obj.addProperty("App::PropertyLink", "Panel", "Sprint R12", "Pannello di riferimento")
        obj.addProperty("App::PropertyLink", "Tool", "Sprint R12", "Utensile definito nel documento")
        obj.addProperty("App::PropertyString", "Face", "Sprint R12", "Faccia di lavorazione")
        obj.addProperty("App::PropertyLength", "Depth", "Sprint R12", "Profondità richiesta")
        obj.addProperty("App::PropertyInteger", "ToolNumber", "Sprint R12", "Numero utensile")
        obj.addProperty("App::PropertyLength", "UStart", "Sprint R12", "Coordinata U iniziale")
        obj.addProperty("App::PropertyLength", "VStart", "Sprint R12", "Coordinata V iniziale")
        obj.addProperty("App::PropertyLength", "UEnd", "Sprint R12", "Coordinata U finale")
        obj.addProperty("App::PropertyLength", "VEnd", "Sprint R12", "Coordinata V finale")
        obj.addProperty("App::PropertyString", "ValidationStatus", "Sprint R12", "Esito della validazione geometrica")
        obj.Panel = panel
        obj.Tool = tool
        obj.Face = operation.face
        obj.Depth = operation.depth
        obj.ToolNumber = operation.tool_number
        obj.UStart = operation.start.x
        obj.VStart = operation.start.y
        obj.UEnd = operation.end.x
        obj.VEnd = operation.end.y
        LinePreviewProxy(obj)
        obj.ViewObject.LineColor = (1.0, 0.0, 0.0)
        obj.ViewObject.LineWidth = 3.0

        doc.recompute()
        Gui.activeDocument().activeView().fitAll()
