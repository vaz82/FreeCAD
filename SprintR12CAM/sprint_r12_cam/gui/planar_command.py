"""GUI for geometric contour, pocket and drill-point planning."""

import FreeCAD as App
import FreeCADGui as Gui
import Part

from sprint_r12_cam.geometry import face_frame
from sprint_r12_cam.operations.planar import (
    DrillPoint,
    RectangularContour,
    RectangularPocket,
)
from sprint_r12_cam.operations.line import Point2D

try:
    from PySide import QtWidgets
except ImportError:
    from PySide import QtGui as QtWidgets


FACES = ("BASE", "TOP", "FRONT", "BACK", "LEFT", "RIGHT")


class PlanarOperationDialog(QtWidgets.QDialog):
    def __init__(self, panel, tools, parent=None):
        super().__init__(parent)
        self.panel = panel
        self.tools = list(tools)
        self.setWindowTitle("Sprint R12 - Lavorazione 2D")
        self.setMinimumWidth(390)

        self.kind = QtWidgets.QComboBox()
        self.kind.addItems(["Contorno rettangolare", "Tasca rettangolare", "Foratura singola"])
        self.face = QtWidgets.QComboBox()
        self.face.addItems(FACES)
        self.tool = QtWidgets.QComboBox()
        for item in self.tools:
            self.tool.addItem(
                "#{} - {} Ø{:.2f} mm".format(
                    item.ToolNumber, item.ToolKind, item.Diameter.Value
                )
            )

        self.u = self._number(50)
        self.v = self._number(50)
        self.width = self._number(100)
        self.height = self._number(80)
        self.depth = self._number(5)
        self.stepdown = self._number(2)
        self.stepover = self._number(0)
        self.side = QtWidgets.QComboBox()
        self.side.addItems(["INSIDE", "OUTSIDE"])

        form = QtWidgets.QFormLayout()
        form.addRow("Lavorazione", self.kind)
        form.addRow("Faccia", self.face)
        form.addRow("Utensile", self.tool)
        form.addRow("Origine / centro U (mm)", self.u)
        form.addRow("Origine / centro V (mm)", self.v)
        form.addRow("Larghezza (mm)", self.width)
        form.addRow("Altezza (mm)", self.height)
        form.addRow("Profondità finale (mm)", self.depth)
        form.addRow("Profondità per passata Z (mm)", self.stepdown)
        form.addRow("Compensazione contorno", self.side)
        form.addRow("Stepover tasca (0 = 70% Ø)", self.stepover)

        self.info = QtWidgets.QLabel()
        self.info.setWordWrap(True)
        self.kind.currentIndexChanged.connect(self._update_visibility)
        self.face.currentTextChanged.connect(self._update_limits)
        self.tool.currentIndexChanged.connect(self._select_tool)
        self._update_visibility()
        self._select_tool(0)

        note = QtWidgets.QLabel(
            "Anteprima geometrica a profondità finale. Le passate in Z "
            "sono generate dal valore inserito. Non sono ancora definiti "
            "affondi, velocità, mandrino, quote sicure "
            "o movimenti macchina. Non esporta TPA."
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
        layout.addWidget(self.info)
        layout.addWidget(note)
        layout.addWidget(box)

    @staticmethod
    def _number(default):
        field = QtWidgets.QDoubleSpinBox()
        field.setRange(0.0, 100000.0)
        field.setDecimals(2)
        field.setSingleStep(5.0)
        field.setSuffix(" mm")
        field.setValue(default)
        return field

    def _update_visibility(self, *_args):
        kind = self.kind.currentIndex()
        self.width.setVisible(kind != 2)
        self.height.setVisible(kind != 2)
        self.stepover.setVisible(kind == 1)
        self.stepdown.setVisible(kind != 2)
        self.side.setVisible(kind == 0)
        self._update_limits()

    def _select_tool(self, index):
        tool = self.tools[index]
        if hasattr(tool, "ReferenceFace"):
            self.face.setCurrentText(tool.ReferenceFace)
        if hasattr(tool, "ReferenceU"):
            self.u.setValue(tool.ReferenceU.Value)
        if hasattr(tool, "ReferenceV"):
            self.v.setValue(tool.ReferenceV.Value)
        self._update_limits()

    def _update_limits(self, *_args):
        frame = face_frame(self.panel, self.face.currentText())
        tool = self.tools[self.tool.currentIndex()]
        self.u.setRange(0.0, frame.u_max)
        self.v.setRange(0.0, frame.v_max)
        self.width.setRange(0.01, frame.u_max)
        self.height.setRange(0.01, frame.v_max)
        max_depth = min(frame.normal_depth_max, tool.CuttingLength.Value)
        self.depth.setRange(0.01, max_depth)
        self.stepdown.setRange(0.01, max_depth)
        self.info.setText(
            "Faccia: U 0–{:.2f} mm, V 0–{:.2f} mm. "
            "Profondità massima geometrica: {:.2f} mm.".format(
                frame.u_max, frame.v_max, max_depth
            )
        )


class CreatePlanarOperationCommand:
    def GetResources(self):
        return {
            "MenuText": "Contorno / tasca / foratura",
            "ToolTip": "Genera geometrie CAM 2D con compensazione utensile",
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
                "Creare prima il setup pannello.",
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
                Gui.getMainWindow(), "Sprint R12 CAM",
                "Definire prima almeno un utensile.",
            )
            return

        dialog = PlanarOperationDialog(panel, tools, Gui.getMainWindow())
        result = dialog.exec() if hasattr(dialog, "exec") else dialog.exec_()
        accepted = (
            QtWidgets.QDialog.Accepted
            if hasattr(QtWidgets.QDialog, "Accepted")
            else QtWidgets.QDialog.DialogCode.Accepted
        )
        if result != accepted:
            return

        tool = tools[dialog.tool.currentIndex()]
        face = dialog.face.currentText()
        depth = dialog.depth.value()
        u, v = dialog.u.value(), dialog.v.value()
        width, height = dialog.width.value(), dialog.height.value()
        stepdown = dialog.stepdown.value()
        kind = dialog.kind.currentIndex()

        try:
            if kind == 0:
                model = RectangularContour(
                    face, u, v, width, height, depth,
                    tool.ToolNumber, dialog.side.currentText(), stepdown,
                )
                planned = model.plan(panel, tool)
                segments = planned.global_segments(panel)
                shape = Part.makeCompound([
                    Part.makeLine(App.Vector(*start), App.Vector(*end))
                    for start, end in segments
                ])
                operation_label = "Contorno {}".format(model.side)
            elif kind == 1:
                model = RectangularPocket(
                    face, u, v, width, height, depth,
                    tool.ToolNumber, dialog.stepover.value(), stepdown,
                )
                planned = model.plan(panel, tool)
                segments = planned.global_segments(panel)
                shape = Part.makeCompound([
                    Part.makeLine(App.Vector(*start), App.Vector(*end))
                    for start, end in segments
                ])
                operation_label = "Tasca raster"
            else:
                model = DrillPoint(
                    face, Point2D(u, v), depth, tool.ToolNumber
                )
                planned = model.plan(panel, tool)
                target = planned.global_center(panel)
                shape = Part.Vertex(App.Vector(*target))
                operation_label = "Foratura singola"
        except (TypeError, ValueError) as exc:
            QtWidgets.QMessageBox.warning(
                Gui.getMainWindow(), "Sprint R12 CAM", str(exc)
            )
            return

        obj = doc.addObject("Part::Feature", "SprintR12PlanarOperation")
        obj.Label = "{} - {} - utensile {}".format(
            operation_label, face, tool.ToolNumber
        )
        obj.Shape = shape
        obj.addProperty("App::PropertyLink", "Panel", "Sprint R12", "Pannello di riferimento")
        obj.addProperty("App::PropertyLink", "Tool", "Sprint R12", "Utensile associato")
        obj.addProperty("App::PropertyString", "OperationType", "Sprint R12", "Tipo lavorazione")
        obj.addProperty("App::PropertyString", "Face", "Sprint R12", "Faccia")
        obj.addProperty("App::PropertyLength", "Depth", "Sprint R12", "Profondità finale")
        obj.addProperty("App::PropertyLength", "Stepdown", "Sprint R12", "Profondità massima per passata Z")
        obj.addProperty("App::PropertyFloatList", "DepthPasses", "Sprint R12", "Profondità delle passate generate")
        obj.addProperty("App::PropertyLength", "U", "Sprint R12", "Origine o centro U")
        obj.addProperty("App::PropertyLength", "V", "Sprint R12", "Origine o centro V")
        obj.addProperty("App::PropertyLength", "Width", "Sprint R12", "Larghezza nominale")
        obj.addProperty("App::PropertyLength", "Height", "Sprint R12", "Altezza nominale")
        obj.addProperty("App::PropertyLength", "Stepover", "Sprint R12", "Passo laterale")
        obj.addProperty("App::PropertyString", "Compensation", "Sprint R12", "Lato compensazione")
        obj.addProperty("App::PropertyString", "PlanningStatus", "Sprint R12", "Stato pianificazione")
        obj.Panel = panel
        obj.Tool = tool
        obj.OperationType = operation_label
        obj.Face = face
        obj.Depth = depth
        obj.Stepdown = stepdown if kind != 2 else 0
        obj.DepthPasses = list(planned.depth_passes) if kind != 2 else [depth]
        obj.U = u
        obj.V = v
        obj.Width = width if kind != 2 else 0
        obj.Height = height if kind != 2 else 0
        obj.Stepover = dialog.stepover.value() if kind == 1 else 0
        obj.Compensation = dialog.side.currentText() if kind == 0 else "N/A"
        obj.PlanningStatus = "Geometria 2D generata; non postprocessata"
        obj.ViewObject.LineColor = (0.0, 0.35, 0.9)
        obj.ViewObject.LineWidth = 2.0

        group = doc.getObject("SprintR12Operations")
        if group is None:
            group = doc.addObject("App::DocumentObjectGroup", "SprintR12Operations")
            group.Label = "Operazioni CAM Sprint R12"
        tool_group_name = "SprintR12ToolOperations_{}".format(tool.ToolNumber)
        tool_group = doc.getObject(tool_group_name)
        if tool_group is None:
            tool_group = doc.addObject("App::DocumentObjectGroup", tool_group_name)
            tool_group.Label = "Utensile {} - lavorazioni".format(tool.ToolNumber)
            group.addObject(tool_group)
        tool_group.addObject(obj)
        doc.recompute()
        Gui.activeDocument().activeView().fitAll()
