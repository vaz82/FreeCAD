"""GUI registration for the Sprint R12 CAM workbench."""

import FreeCADGui as Gui


class SprintR12CAMWorkbench(Gui.Workbench):
    MenuText = "Sprint R12 CAM"
    ToolTip = "CAD/CAM per Uniteam Sprint R12"
    Icon = ""

    def Initialize(self):
        from sprint_r12_cam.gui.setup_command import CreateSetupCommand
        from sprint_r12_cam.gui.line_command import CreateLineCommand
        from sprint_r12_cam.gui.tool_command import CreateToolCommand

        Gui.addCommand("SprintR12_CreateSetup", CreateSetupCommand())
        Gui.addCommand("SprintR12_CreateLine", CreateLineCommand())
        Gui.addCommand("SprintR12_CreateTool", CreateToolCommand())

        self.appendToolbar(
            "Sprint R12 - Setup",
            ["SprintR12_CreateSetup", "SprintR12_CreateTool", "SprintR12_CreateLine"],
        )
        self.appendMenu(
            ["Sprint R12 CAM"],
            ["SprintR12_CreateSetup", "SprintR12_CreateTool", "SprintR12_CreateLine"],
        )

    def GetClassName(self):
        return "Gui::PythonWorkbench"


Gui.addWorkbench(SprintR12CAMWorkbench())
