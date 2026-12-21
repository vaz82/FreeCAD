"""GUI command for creating editable 2D profile geometry on a panel face."""

import FreeCAD as App
import FreeCADGui as Gui
import Part

from sprint_r12_cam.geometry import face_frame
from sprint_r12_cam.operations import primitives

try:
    from PySide import QtWidgets
except ImportError:
    from PySide import QtGui as QtWidgets


FACES = ("BASE", "TOP", "FRONT", "BACK", "LEFT", "RIGHT")
KINDS = ("Rettangolo", "Cerchio", "Arco", "Polilinea", "Poligono", "Ellisse")


class PrimitiveDialog(QtWidgets.QDialog):
    def __init__(self, panel, parent=None):
        super().__init__(parent)
        self.panel = panel
        self.setWindowTitle("Sprint R12 - Disegno profilo 2D")
        self.setMinimumWidth(420)

        self.kind = QtWidgets.QComboBox()
        self.kind.addItems(KINDS)
        self.face = QtWidgets.QComboBox()
        self.face.addItems(FACES)
        self.x = self._number(50)
        self.y = self._number(50)
        self.width = self._number(100)
        self.height = self._number(80)
        self.radius = self._number(40)
        self.radius_y = self._number(25)
        self.sides = QtWidgets.QSpinBox()
        self.sides.setRange(3, 128)
        self.sides.setValue(6)
        self.rotation = self._number(0)
        self.start_angle = self._number(0)
        self.end_angle = self._number(90)
        self.points = QtWidgets.QLineEdit("0,0; 100,0; 100,100")
        self.points.setPlaceholderText("X,Y; X,Y; X,Y ...")
        self.close_polyline = QtWidgets.QCheckBox("Chiudi la polilinea")
        self.close_polyline.setChecked(True)
        self.info = QtWidgets.QLabel()
        self.info.setWordWrap(True)

        form = QtWidgets.QFormLayout()
        form.addRow("Profilo", self.kind)
        form.addRow("Faccia pannello", self.face)
        form.addRow("Centro / origine X (mm)", self.x)
        form.addRow("Centro / origine Y (mm)", self.y)
        form.addRow("Larghezza (mm)", self.width)
        form.addRow("Altezza (mm)", self.height)
        form.addRow("Raggio X / raggio (mm)", self.radius)
        form.addRow("Raggio Y (mm)", self.radius_y)
        form.addRow("Numero lati", self.sides)
        form.addRow("Rotazione (gradi)", self.rotation)
        form.addRow("Angolo iniziale (gradi)", self.start_angle)
        form.addRow("Angolo finale (gradi)", self.end_angle)
        form.addRow("Punti polilinea", self.points)
        form.addRow("", self.close_polyline)

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QtWidgets.QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.info)
        layout.addWidget(buttons)
        self.kind.currentIndexChanged.connect(self._visibility)
        self.face.currentTextChanged.connect(self._limits)
        self._visibility()
        self._limits()

    @staticmethod
    def _number(default):
        field = QtWidgets.QDoubleSpinBox()
        field.setRange(-100000, 100000)
        field.setDecimals(2)
        field.setSingleStep(5)
        field.setSuffix(" mm")
        field.setValue(default)
        return field

    def _visibility(self, *_):
        kind = self.kind.currentIndex()
        self.width.setVisible(kind == 0)
        self.height.setVisible(kind == 0)
        self.radius.setVisible(kind in (1, 2, 4))
        self.radius_y.setVisible(kind == 5)
        self.sides.setVisible(kind == 4)
        self.rotation.setVisible(kind in (4, 5))
        self.start_angle.setVisible(kind == 2)
        self.end_angle.setVisible(kind == 2)
        self.points.setVisible(kind == 3)
        self.close_polyline.setVisible(kind == 3)
        self._limits()

    def _limits(self, *_):
        frame = face_frame(self.panel, self.face.currentText())
        self.info.setText(
            "Coordinate locali della faccia: X 0–{:.2f} mm, Y 0–{:.2f} mm. "
            "Il profilo viene appoggiato sulla superficie del pannello.".format(
                frame.u_max, frame.v_max
            )
        )


class ProfileGeometryProxy:
    """Rebuild the profile when its stored face or point coordinates change."""

    def __init__(self, obj):
        obj.Proxy = self

    def execute(self, obj):
        values = list(obj.ProfilePoints)
        if len(values) < 4 or len(values) % 2:
            return
        frame = face_frame(obj.Panel, obj.Face)
        edges = []
        for index in range(0, len(values) - 2, 2):
            u1, v1 = values[index], values[index + 1]
            u2, v2 = values[index + 2], values[index + 3]
            p1 = frame.point(u1, v1, 0.3)
            p2 = frame.point(u2, v2, 0.3)
            edges.append(Part.makeLine(App.Vector(*p1), App.Vector(*p2)))
        obj.Shape = Part.makeCompound(edges)

    def __getstate__(self):
        return None

    def __setstate__(self, state):
        pass


class CreatePrimitiveCommand:
    def GetResources(self):
        return {
            "MenuText": "Disegna profilo 2D",
            "ToolTip": "Disegna rettangoli, cerchi, archi, polilinee, poligoni ed ellissi",
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        doc = App.ActiveDocument
        panel = next((obj for obj in Gui.Selection.getSelection()
                      if hasattr(obj, "PanelLength") and hasattr(obj, "PanelHeight")
                      and hasattr(obj, "PanelThickness")), None)
        if panel is None:
            panel = doc.getObject("SprintR12Panel")
        if panel is None:
            QtWidgets.QMessageBox.warning(
                Gui.getMainWindow(), "Sprint R12 CAM",
                "Creare prima il setup pannello."
            )
            return

        dialog = PrimitiveDialog(panel, Gui.getMainWindow())
        result = dialog.exec() if hasattr(dialog, "exec") else dialog.exec_()
        accepted = (QtWidgets.QDialog.Accepted if hasattr(QtWidgets.QDialog, "Accepted")
                    else QtWidgets.QDialog.DialogCode.Accepted)
        if result != accepted:
            return

        kind = dialog.kind.currentIndex()
        x, y = dialog.x.value(), dialog.y.value()
        try:
            if kind == 0:
                profile = primitives.rectangle(x, y, dialog.width.value(), dialog.height.value())
            elif kind == 1:
                profile = primitives.circle(x, y, dialog.radius.value())
            elif kind == 2:
                profile = primitives.arc(x, y, dialog.radius.value(),
                                         dialog.start_angle.value(), dialog.end_angle.value())
            elif kind == 3:
                points = []
                for item in dialog.points.text().split(";"):
                    values = [value.strip() for value in item.split(",")]
                    if len(values) != 2:
                        raise ValueError("Ogni punto deve avere formato X,Y")
                    points.append((float(values[0]), float(values[1])))
                profile = primitives.polyline(points, closed=dialog.close_polyline.isChecked())
            elif kind == 4:
                profile = primitives.regular_polygon(
                    x, y, dialog.radius.value(), dialog.sides.value(),
                    dialog.rotation.value()
                )
            else:
                profile = primitives.ellipse(
                    x, y, dialog.radius.value(), dialog.radius_y.value(),
                    dialog.rotation.value()
                )

            frame = face_frame(panel, dialog.face.currentText())
            edges = []
            for index in range(len(profile.points) - 1):
                u1, v1 = profile.points[index]
                u2, v2 = profile.points[index + 1]
                for u, v in ((u1, v1), (u2, v2)):
                    if not (0 <= u <= frame.u_max and 0 <= v <= frame.v_max):
                        raise ValueError("Il profilo esce dai limiti della faccia selezionata")
                p1 = frame.point(u1, v1, 0.3)
                p2 = frame.point(u2, v2, 0.3)
                edges.append(Part.makeLine(App.Vector(*p1), App.Vector(*p2)))
            shape = Part.makeCompound(edges)
        except (TypeError, ValueError) as exc:
            QtWidgets.QMessageBox.warning(Gui.getMainWindow(), "Sprint R12 CAM", str(exc))
            return

        labels = ("Rettangolo", "Cerchio", "Arco", "Polilinea", "Poligono", "Ellisse")
        obj = doc.addObject("Part::FeaturePython", "SprintR12Profile")
        obj.Label = "{} - {}".format(labels[kind], dialog.face.currentText())
        obj.Shape = shape
        obj.addProperty("App::PropertyLink", "Panel", "Sprint R12", "Pannello di riferimento")
        obj.addProperty("App::PropertyString", "Face", "Sprint R12", "Faccia di disegno")
        obj.addProperty("App::PropertyString", "ProfileType", "Sprint R12", "Tipo di profilo")
        obj.addProperty("App::PropertyFloatList", "ProfilePoints", "Sprint R12", "Punti locali X/Y")
        obj.addProperty("App::PropertyBool", "Closed", "Sprint R12", "Profilo chiuso")
        obj.Panel = panel
        obj.Face = dialog.face.currentText()
        obj.ProfileType = profile.kind
        obj.ProfilePoints = [coordinate for point in profile.points for coordinate in point]
        obj.Closed = profile.closed
        obj.addProperty("App::PropertyString", "GeometryStatus", "Sprint R12", "Stato geometria")
        obj.GeometryStatus = "Geometria CAD 2D; non associata a utensile"
        obj.ViewObject.LineColor = (0.85, 0.25, 0.05)
        obj.ViewObject.LineWidth = 2.0
        ProfileGeometryProxy(obj)
        obj.ViewObject.Visibility = True
        doc.recompute()

        group = doc.getObject("SprintR12CADProfiles")
        if group is None:
            group = doc.addObject("App::DocumentObjectGroup", "SprintR12CADProfiles")
            group.Label = "Profili CAD 2D"
        group.addObject(obj)
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(obj)
        Gui.activeDocument().activeView().fitAll()
