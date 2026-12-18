"""GUI registration for the Sprint R12 CAM workbench."""

import FreeCADGui as Gui


class SprintR12CAMWorkbench(Gui.Workbench):
    MenuText = "Sprint R12 CAM"
    ToolTip = "CAD/CAM per Uniteam Sprint R12"
    Icon = ""

    def Initialize(self):
        self.appendMenu(
            "Sprint R12 CAM",
            ["SprintR12CAM_CreateSetup", "SprintR12CAM_CreateLine"],
        )
        self.appendToolbar(
            "Sprint R12 CAM",
            ["SprintR12CAM_CreateSetup", "SprintR12CAM_CreateLine"],
        )

    def GetClassName(self):
        return "Gui::PythonWorkbench"


Gui.addWorkbench(SprintR12CAMWorkbench())
