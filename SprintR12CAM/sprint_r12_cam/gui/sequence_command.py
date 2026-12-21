"""Manual CAM operation sequencing and tool grouping manager."""

import FreeCAD as App
import FreeCADGui as Gui

try:
    from PySide import QtWidgets, QtCore
except ImportError:
    from PySide import QtGui as QtWidgets
    from PySide import QtCore


def _is_cam_operation(obj):
    return (
        hasattr(obj, "Tool")
        and obj.Tool is not None
        and (hasattr(obj, "OperationType") or hasattr(obj, "UStart")
             or hasattr(obj, "SourceProfile"))
    )


def _tool_number(obj):
    tool = getattr(obj, "Tool", None)
    return int(getattr(tool, "ToolNumber", 0) or 0)


def _root_group(doc):
    root = doc.getObject("SprintR12Operations")
    if root is None:
        root = doc.addObject("App::DocumentObjectGroup", "SprintR12Operations")
        root.Label = "Operazioni CAM Sprint R12"
    if not hasattr(root, "OperationOrder"):
        root.addProperty(
            "App::PropertyStringList", "OperationOrder", "Sprint R12",
            "Ordine persistente delle lavorazioni CAM"
        )
    if not hasattr(root, "SequenceMode"):
        root.addProperty(
            "App::PropertyEnumeration", "SequenceMode", "Sprint R12",
            "Modalità di ordinamento della sequenza CAM"
        )
        root.SequenceMode = ["MANUAL", "BY_TOOL"]
    return root


class OperationSequenceDialog(QtWidgets.QDialog):
    def __init__(self, doc, parent=None):
        super().__init__(parent)
        self.doc = doc
        self.root = _root_group(doc)
        self.setWindowTitle("Sprint R12 - Sequenza lavorazioni")
        self.setMinimumSize(680, 440)

        self.list = QtWidgets.QListWidget()
        self.list.setDragDropMode(QtWidgets.QAbstractItemView.InternalMove)
        self.list.setDefaultDropAction(QtCore.Qt.MoveAction)
        self.list.setDragDropOverwriteMode(False)
        self.list.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)

        self.up = QtWidgets.QPushButton("Sposta su")
        self.down = QtWidgets.QPushButton("Sposta giù")
        self.optimize = QtWidgets.QPushButton("Raggruppa per utensile")
        self.manual = QtWidgets.QPushButton("Mantieni ordine manuale")
        self.status = QtWidgets.QLabel(
            "Trascinare le righe per definire l'ordine. La sequenza manuale "
            "viene salvata nel documento FreeCAD."
        )
        self.status.setWordWrap(True)

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        self.up.clicked.connect(lambda: self._move(-1))
        self.down.clicked.connect(lambda: self._move(1))
        self.optimize.clicked.connect(self._sort_by_tool)
        self.manual.clicked.connect(self._set_manual)
        self.list.model().rowsMoved.connect(self._manual_changed)
        buttons.accepted.connect(self._save_and_accept)
        buttons.rejected.connect(self.reject)

        controls = QtWidgets.QHBoxLayout()
        controls.addWidget(self.up)
        controls.addWidget(self.down)
        controls.addStretch(1)
        controls.addWidget(self.optimize)
        controls.addWidget(self.manual)

        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(self.list)
        layout.addLayout(controls)
        layout.addWidget(self.status)
        layout.addWidget(buttons)

        self._load()

    def _operations(self):
        return [obj for obj in self.doc.Objects if _is_cam_operation(obj)]

    def _load(self):
        operations = self._operations()
        stored = list(getattr(self.root, "OperationOrder", []))
        by_name = {obj.Name: obj for obj in operations}
        ordered = [by_name.pop(name) for name in stored if name in by_name]
        ordered.extend(sorted(
            by_name.values(),
            key=lambda obj: (
                int(getattr(obj, "SequenceOrder", 0)),
                obj.Label.lower()
            )
        ))
        self._populate(ordered)
        if not operations:
            self.status.setText("Non ci sono ancora lavorazioni CAM nel documento.")

    def _populate(self, operations):
        self._populating = True
        self.list.clear()
        for index, obj in enumerate(operations, 1):
            item = QtWidgets.QListWidgetItem(
                "{:02d}   T{}   {}   [{}]".format(
                    index, _tool_number(obj), obj.Label,
                    getattr(obj, "Face", "—")
                )
            )
            item.setData(QtCore.Qt.UserRole, obj.Name)
            self.list.addItem(item)
        self._renumber()
        self._populating = False

    def _renumber(self):
        for index in range(self.list.count()):
            item = self.list.item(index)
            obj = self.doc.getObject(item.data(QtCore.Qt.UserRole))
            label = obj.Label if obj else item.text()
            face = getattr(obj, "Face", "—") if obj else "—"
            number = _tool_number(obj) if obj else 0
            item.setText("{:02d}   T{}   {}   [{}]".format(
                index + 1, number, label, face
            ))

    def _move(self, delta):
        row = self.list.currentRow()
        target = row + delta
        if row < 0 or target < 0 or target >= self.list.count():
            return
        item = self.list.takeItem(row)
        self.list.insertItem(target, item)
        self.list.setCurrentRow(target)
        self._renumber()
        self._manual_changed()

    def _sort_by_tool(self):
        names = [
            self.list.item(i).data(QtCore.Qt.UserRole)
            for i in range(self.list.count())
        ]
        operations = [self.doc.getObject(name) for name in names]
        operations.sort(key=lambda obj: (_tool_number(obj), names.index(obj.Name)))
        self._populate(operations)
        self.root.SequenceMode = "BY_TOOL"
        self.status.setText(
            "Sequenza raggruppata per numero utensile. Puoi ancora riordinare "
            "manualmente le singole lavorazioni."
        )

    def _set_manual(self):
        self.root.SequenceMode = "MANUAL"
        self.status.setText(
            "Modalità manuale: verrà rispettato l'ordine visualizzato."
        )

    def _manual_changed(self, *_):
        if getattr(self, "_populating", False):
            return
        if self.root.SequenceMode == "BY_TOOL":
            self.root.SequenceMode = "MANUAL"
        self.status.setText(
            "Ordine manuale. I cambi utensile sono indicati dai passaggi "
            "tra numeri T differenti; non viene generato codice macchina."
        )

    def _save_and_accept(self):
        names = [
            self.list.item(i).data(QtCore.Qt.UserRole)
            for i in range(self.list.count())
        ]
        self.root.OperationOrder = names
        for index, name in enumerate(names, 1):
            obj = self.doc.getObject(name)
            if obj is not None:
                if not hasattr(obj, "SequenceOrder"):
                    obj.addProperty(
                        "App::PropertyInteger", "SequenceOrder", "Sprint R12",
                        "Posizione nella sequenza CAM"
                    )
                obj.SequenceOrder = index
        self.doc.recompute()
        self.accept()


class ManageOperationSequenceCommand:
    def GetResources(self):
        return {
            "MenuText": "Ordina lavorazioni CAM",
            "ToolTip": "Riordina manualmente le lavorazioni e raggruppale per utensile",
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        doc = App.ActiveDocument
        operations = [obj for obj in doc.Objects if _is_cam_operation(obj)]
        if not operations:
            QtWidgets.QMessageBox.information(
                Gui.getMainWindow(), "Sprint R12 CAM",
                "Non ci sono lavorazioni CAM da ordinare."
            )
            return
        dialog = OperationSequenceDialog(doc, Gui.getMainWindow())
        result = dialog.exec() if hasattr(dialog, "exec") else dialog.exec_()
        accepted = (
            QtWidgets.QDialog.Accepted
            if hasattr(QtWidgets.QDialog, "Accepted")
            else QtWidgets.QDialog.DialogCode.Accepted
        )
        if result == accepted:
            Gui.Selection.clearSelection()
            doc.recompute()
