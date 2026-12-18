"""GUI registration for the Sprint R12 CAM workbench."""

import FreeCADGui as Gui


class SprintR12CAMWorkbench(Gui.Workbench):
    MenuText = "Sprint R12 CAM"
    ToolTip = "CAD/CAM per Uniteam Sprint R12"
    Icon = ""

    def Initialize(self):
        # Commands are added here as their GUI implementations become ready.
        pass

    def GetClassName(self):
        return "Gui::PythonWorkbench"


Gui.addWorkbench(SprintR12CAMWorkbench())
