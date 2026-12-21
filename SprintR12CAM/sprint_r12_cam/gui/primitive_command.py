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
        self.z = self._number(0)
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
        self.points_label = QtWidgets.QLabel("Punti polilinea")
        self.close_polyline = QtWidgets.QCheckBox("Chiudi la polilinea")
        self.close_polyline.setChecked(True)
        self.info = QtWidgets.QLabel()
        self.info.setWordWrap(True)

        form = QtWidgets.QFormLayout()
        form.addRow("Profilo", self.kind)
        form.addRow("Faccia pannello", self.face)
        form.addRow("Coordinata globale X (mm)", self.x)
        form.addRow("Coordinata globale Y (mm)", self.y)
        form.addRow("Coordinata globale Z (mm)", self.z)
        form.addRow("Larghezza (mm)", self.width)
        form.addRow("Altezza (mm)", self.height)
        form.addRow("Raggio X / raggio (mm)", self.radius)
        form.addRow("Raggio Y (mm)", self.radius_y)
        form.addRow("Numero lati", self.sides)
        form.addRow("Rotazione (gradi)", self.rotation)
        form.addRow("Angolo iniziale (gradi)", self.start_angle)
        form.addRow("Angolo finale (gradi)", self.end_angle)
        form.addRow(self.points_label, self.points)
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
        face = self.face.currentText()
        frame = face_frame(self.panel, face)
        length = float(self.panel.PanelLength.Value)
        height = float(self.panel.PanelHeight.Value)
        thickness = float(self.panel.PanelThickness.Value)
        limits = {
            "BASE": ((length, 0), (height, 0), (0, 0)),
            "TOP": ((length, 0), (height, 0), (thickness, thickness)),
            "FRONT": ((length, 0), (0, 0), (thickness, 0)),
            "BACK": ((length, 0), (height, height), (thickness, 0)),
            "LEFT": ((0, 0), (height, 0), (thickness, 0)),
            "RIGHT": ((length, length), (height, 0), (thickness, 0)),
        }
        (x_max, x_fixed), (y_max, y_fixed), (z_max, z_fixed) = limits[face]
        self.x.setRange(x_fixed if face in ("LEFT", "RIGHT") else 0,
                        x_fixed if face in ("LEFT", "RIGHT") else x_max)
        self.y.setRange(y_fixed if face in ("FRONT", "BACK") else 0,
                        y_fixed if face in ("FRONT", "BACK") else y_max)
        self.z.setRange(z_fixed if face in ("BASE", "TOP") else 0,
                        z_fixed if face in ("BASE", "TOP") else z_max)
        self.x.setEnabled(face not in ("LEFT", "RIGHT"))
        self.y.setEnabled(face not in ("FRONT", "BACK"))
        self.z.setEnabled(face not in ("BASE", "TOP"))
        if face in ("LEFT", "RIGHT"):
            self.x.setValue(x_fixed)
        if face in ("FRONT", "BACK"):
            self.y.setValue(y_fixed)
        if face in ("BASE", "TOP"):
            self.z.setValue(z_fixed)
        axis_u, axis_v = {
            "BASE": ("X", "Y"), "TOP": ("X", "Y"),
            "FRONT": ("X", "Z"), "BACK": ("X", "Z"),
            "LEFT": ("Y", "Z"), "RIGHT": ("Y", "Z"),
        }[face]
        self.points_label.setText("Punti " + axis_u + "," + axis_v)
        self.points.setPlaceholderText(
            "{} , {}; {}, {}; {}, {}".format(axis_u, axis_v, axis_u, axis_v, axis_u, axis_v)
        )
        self.width.setSuffix(" mm · " + axis_u)
        self.height.setSuffix(" mm · " + axis_v)
        self.info.setText(
            "Coordinate globali XYZ. Sulla faccia {} le dimensioni del profilo "
            "seguono gli assi {} e {}. Profondità normale gestita dal CAM.".format(
                face, axis_u, axis_v
            )
        )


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
        x, y, z = dialog.x.value(), dialog.y.value(), dialog.z.value()
        face = dialog.face.currentText()
        if face in ("BASE", "TOP"):
            u, v = x, y
        elif face in ("FRONT", "BACK"):
            u, v = x, z
        else:
            u, v = y, z
        try:
            if kind == 0:
                profile = primitives.rectangle(u, v, dialog.width.value(), dialog.height.value())
            elif kind == 1:
                profile = primitives.circle(u, v, dialog.radius.value())
            elif kind == 2:
                profile = primitives.arc(u, v, dialog.radius.value(),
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
                    u, v, dialog.radius.value(), dialog.sides.value(),
                    dialog.rotation.value()
                )
            else:
                profile = primitives.ellipse(
                    u, v, dialog.radius.value(), dialog.radius_y.value(),
                    dialog.rotation.value()
                )

            frame = face_frame(panel, dialog.face.currentText())
            edges = []
            matrix = App.Matrix()
            for row in range(3):
                matrix_value = (frame.u_axis[row], frame.v_axis[row], frame.normal[row])
                for column, value in enumerate(matrix_value):
                    setattr(matrix, "A{}{}".format(row + 1, column + 1), value)
            matrix.A14, matrix.A24, matrix.A34 = frame.point(0, 0, 0.3)
            for entity in profile.entities:
                if entity.kind == "LINE":
                    x1, y1, x2, y2 = entity.data
                    for u, v in ((x1, y1), (x2, y2)):
                        if not (0 <= u <= frame.u_max and 0 <= v <= frame.v_max):
                            raise ValueError("Il profilo esce dai limiti della faccia selezionata")
                    edge = Part.makeLine(App.Vector(x1, y1, 0), App.Vector(x2, y2, 0))
                elif entity.kind == "CIRCLE":
                    cx, cy, radius = entity.data
                    if not (radius <= cx <= frame.u_max-radius and radius <= cy <= frame.v_max-radius):
                        raise ValueError("Il cerchio esce dai limiti della faccia selezionata")
                    edge = Part.Circle(App.Vector(cx, cy, 0), App.Vector(0, 0, 1), radius).toShape()
                elif entity.kind == "ARC":
                    cx, cy, radius, start, end = entity.data
                    if not (0 <= cx-radius and cx+radius <= frame.u_max and 0 <= cy-radius and cy+radius <= frame.v_max):
                        raise ValueError("L'arco esce dai limiti della faccia selezionata")
                    circle = Part.Circle(App.Vector(cx, cy, 0), App.Vector(0, 0, 1), radius)
                    edge = Part.ArcOfCircle(circle, start * 3.141592653589793 / 180.0, end * 3.141592653589793 / 180.0).toShape()
                elif entity.kind == "ELLIPSE":
                    from math import cos, sin, radians
                    cx, cy, rx, ry, angle = entity.data
                    a = radians(angle)
                    major1 = App.Vector(cx + rx*cos(a), cy + rx*sin(a), 0)
                    major2 = App.Vector(cx - rx*cos(a), cy - rx*sin(a), 0)
                    minor1 = App.Vector(cx - ry*sin(a), cy + ry*cos(a), 0)
                    extent_x = (rx*rx*cos(a)**2 + ry*ry*sin(a)**2) ** 0.5
                    extent_y = (rx*rx*sin(a)**2 + ry*ry*cos(a)**2) ** 0.5
                    if (cx-extent_x < 0 or cy-extent_y < 0 or
                            cx+extent_x > frame.u_max or cy+extent_y > frame.v_max):
                        raise ValueError("L'ellisse esce dai limiti della faccia selezionata")
                    edge = Part.Ellipse(major1, major2, minor1).toShape()
                edge = edge.copy()
                edge.transformShape(matrix)
                edges.append(edge)
            shape = Part.makeCompound(edges)
        except (TypeError, ValueError) as exc:
            QtWidgets.QMessageBox.warning(Gui.getMainWindow(), "Sprint R12 CAM", str(exc))
            return

        labels = ("Rettangolo", "Cerchio", "Arco", "Polilinea", "Poligono", "Ellisse")
        obj = doc.addObject("Part::Feature", "SprintR12Profile")
        obj.Label = "{} - {}".format(labels[kind], dialog.face.currentText())
        obj.Shape = shape
        obj.addProperty("App::PropertyLink", "Panel", "Sprint R12", "Pannello di riferimento")
        obj.addProperty("App::PropertyString", "Face", "Sprint R12", "Faccia di disegno")
        obj.addProperty("App::PropertyString", "ProfileType", "Sprint R12", "Tipo di profilo")
        obj.addProperty("App::PropertyString", "GeometryModel", "Sprint R12", "Modello geometrico analitico")
        obj.addProperty("App::PropertyBool", "Closed", "Sprint R12", "Profilo chiuso")
        obj.Panel = panel
        obj.Face = dialog.face.currentText()
        obj.ProfileType = profile.kind
        obj.GeometryModel = "OpenCASCADE exact edges: " + ", ".join(entity.kind for entity in profile.entities)
        obj.Closed = profile.closed
        obj.addProperty("App::PropertyString", "GeometryStatus", "Sprint R12", "Stato geometria")
        obj.GeometryStatus = "Curve native OpenCASCADE; cerchi, archi ed ellissi non tassellati"
        obj.ViewObject.LineColor = (0.85, 0.25, 0.05)
        obj.ViewObject.LineWidth = 2.0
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
