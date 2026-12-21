"""Convert a selected closed CAD profile into a CAM contour preview."""

import FreeCAD as App
import FreeCADGui as Gui
import Part

from sprint_r12_cam.geometry import face_frame

try:
    from PySide import QtWidgets
except ImportError:
    from PySide import QtGui as QtWidgets


class ProfileCamDialog(QtWidgets.QDialog):
    def __init__(self, profile, tools, parent=None):
        super().__init__(parent)
        self.profile = profile
        self.tools = list(tools)
        self.setWindowTitle("Sprint R12 - Converti profilo CAD in CAM")
        self.setMinimumWidth(390)

        self.tool = QtWidgets.QComboBox()
        for item in self.tools:
            self.tool.addItem(
                "#{} - {} Ø{:.2f} mm".format(
                    item.ToolNumber, item.ToolKind, item.Diameter.Value
                )
            )
        self.depth = self._number(5.0)
        self.stepdown = self._number(2.0)
        self.compensation = QtWidgets.QComboBox()
        self.compensation.addItem("Centro utensile (senza compensazione)", "CENTER")
        self.compensation.addItem("Interna", "INSIDE")
        self.compensation.addItem("Esterna", "OUTSIDE")

        form = QtWidgets.QFormLayout()
        form.addRow("Utensile", self.tool)
        form.addRow("Profondità finale (mm)", self.depth)
        form.addRow("Profondità per passata Z (mm)", self.stepdown)
        form.addRow("Compensazione", self.compensation)

        self.info = QtWidgets.QLabel()
        self.info.setWordWrap(True)
        self.info.setText(
            "Profilo: {} · faccia {}. Il percorso CAM mantiene le curve native "
            "OpenCASCADE del profilo sorgente.".format(profile.Label, profile.Face)
        )

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QtWidgets.QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.info)
        layout.addWidget(buttons)
        self.tool.currentIndexChanged.connect(self._limits)
        self._limits()

    @staticmethod
    def _number(default):
        field = QtWidgets.QDoubleSpinBox()
        field.setRange(0.01, 100000.0)
        field.setDecimals(2)
        field.setSingleStep(1.0)
        field.setSuffix(" mm")
        field.setValue(default)
        return field

    def _limits(self, *_):
        tool = self.tools[self.tool.currentIndex()]
        frame = face_frame(self.profile.Panel, self.profile.Face)
        maximum = min(frame.normal_depth_max, tool.CuttingLength.Value)
        self.depth.setRange(0.01, maximum)
        self.stepdown.setRange(0.01, maximum)


class CreateProfileCamCommand:
    def GetResources(self):
        return {
            "MenuText": "Converti profilo CAD in CAM",
            "ToolTip": "Crea un contorno CAM dal profilo CAD selezionato",
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        doc = App.ActiveDocument
        selected = Gui.Selection.getSelection()
        profile = next(
            (obj for obj in selected
             if hasattr(obj, "GeometryModel") and hasattr(obj, "ProfileType")
             and hasattr(obj, "Panel") and hasattr(obj, "Face")),
            None,
        )
        if profile is None:
            QtWidgets.QMessageBox.warning(
                Gui.getMainWindow(), "Sprint R12 CAM",
                "Selezionare un profilo CAD 2D nell'albero."
            )
            return
        if not profile.Closed:
            QtWidgets.QMessageBox.warning(
                Gui.getMainWindow(), "Sprint R12 CAM",
                "Il profilo selezionato è aperto. Per ora la conversione CAM "
                "è disponibile solo per contorni chiusi."
            )
            return

        tools = [
            obj for obj in doc.Objects
            if hasattr(obj, "ToolNumber") and hasattr(obj, "Diameter")
            and hasattr(obj, "CuttingLength")
        ]
        if not tools:
            QtWidgets.QMessageBox.warning(
                Gui.getMainWindow(), "Sprint R12 CAM",
                "Definire prima almeno un utensile."
            )
            return

        dialog = ProfileCamDialog(profile, tools, Gui.getMainWindow())
        result = dialog.exec() if hasattr(dialog, "exec") else dialog.exec_()
        accepted = (
            QtWidgets.QDialog.Accepted
            if hasattr(QtWidgets.QDialog, "Accepted")
            else QtWidgets.QDialog.DialogCode.Accepted
        )
        if result != accepted:
            return

        tool = tools[dialog.tool.currentIndex()]
        try:
            frame = face_frame(profile.Panel, profile.Face)
            wire = Part.Wire(profile.Shape.Edges)
            if not wire.isClosed():
                raise ValueError("La geometria CAD non forma un contorno chiuso valido")
            compensation = dialog.compensation.currentData()
            if compensation == "CENTER":
                cam_shape = wire
            else:
                radius = tool.Diameter.Value / 2.0
                offset = radius if compensation == "OUTSIDE" else -radius
                cam_shape = wire.makeOffset2D(offset, 0, False, False, True)
                if cam_shape.isNull() or not cam_shape.Edges:
                    raise ValueError("OpenCASCADE non ha prodotto un offset valido per questo profilo")
            cam_shape = cam_shape.copy()
            cam_shape.translate(App.Vector(
                -frame.normal[0] * (dialog.depth.value() + 0.3),
                -frame.normal[1] * (dialog.depth.value() + 0.3),
                -frame.normal[2] * (dialog.depth.value() + 0.3)
            ))
        except (TypeError, ValueError, RuntimeError) as exc:
            QtWidgets.QMessageBox.warning(
                Gui.getMainWindow(), "Sprint R12 CAM", str(exc)
            )
            return
        depth = dialog.depth.value()
        stepdown = dialog.stepdown.value()
        depth_passes = []
        current = stepdown
        while current < depth:
            depth_passes.append(current)
            current += stepdown
        depth_passes.append(depth)

        obj = doc.addObject("Part::Feature", "SprintR12ProfileContour")
        obj.Label = "Contorno CAM - {} - utensile {}".format(
            profile.Label, tool.ToolNumber
        )
        obj.Shape = cam_shape
        obj.addProperty("App::PropertyLink", "Panel", "Sprint R12", "Pannello di riferimento")
        obj.addProperty("App::PropertyLink", "SourceProfile", "Sprint R12", "Profilo CAD sorgente")
        obj.addProperty("App::PropertyLink", "Tool", "Sprint R12", "Utensile associato")
        obj.addProperty("App::PropertyString", "OperationType", "Sprint R12", "Tipo lavorazione")
        obj.addProperty("App::PropertyString", "Face", "Sprint R12", "Faccia lavorata")
        obj.addProperty("App::PropertyString", "Compensation", "Sprint R12", "Compensazione")
        obj.addProperty("App::PropertyLength", "Depth", "Sprint R12", "Profondità finale")
        obj.addProperty("App::PropertyLength", "Stepdown", "Sprint R12", "Profondità per passata")
        obj.addProperty("App::PropertyFloatList", "DepthPasses", "Sprint R12", "Passate Z")
        obj.addProperty("App::PropertyString", "PathGeometry", "Sprint R12", "Geometria CAM nativa")
        obj.addProperty("App::PropertyString", "PlanningStatus", "Sprint R12", "Stato pianificazione")
        obj.Panel = profile.Panel
        obj.SourceProfile = profile
        obj.Tool = tool
        obj.OperationType = "NATIVE_PROFILE_CONTOUR_" + compensation
        obj.Face = planned.face
        obj.Compensation = dialog.compensation.currentData()
        obj.Depth = planned.depth
        obj.Stepdown = dialog.stepdown.value()
        obj.DepthPasses = depth_passes
        obj.PathGeometry = "OpenCASCADE exact edges; no curve tessellation"
        obj.PlanningStatus = (
            "Contorno geometrico nativo generato; non simulato e non postprocessato"
        )
        obj.ViewObject.LineColor = (0.0, 0.35, 0.9)
        obj.ViewObject.LineWidth = 2.0

        root = doc.getObject("SprintR12Operations")
        if root is None:
            root = doc.addObject("App::DocumentObjectGroup", "SprintR12Operations")
            root.Label = "Operazioni CAM Sprint R12"
        group_name = "SprintR12ToolOperations_{}".format(tool.ToolNumber)
        tool_group = doc.getObject(group_name)
        if tool_group is None:
            tool_group = doc.addObject("App::DocumentObjectGroup", group_name)
            tool_group.Label = "Utensile {} - lavorazioni".format(tool.ToolNumber)
            root.addObject(tool_group)
        tool_group.addObject(obj)
        doc.recompute()
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(obj)
        Gui.activeDocument().activeView().fitAll()
