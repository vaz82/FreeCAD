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
        from sprint_r12_cam.gui.planar_command import CreatePlanarOperationCommand
        from sprint_r12_cam.gui.primitive_command import CreatePrimitiveCommand
        from sprint_r12_cam.gui.profile_cam_command import CreateProfileCamCommand
        from sprint_r12_cam.gui.sequence_command import ManageOperationSequenceCommand

        commands = [
            ("SprintR12_CreateSetup", CreateSetupCommand()),
            ("SprintR12_CreateTool", CreateToolCommand()),
            ("SprintR12_CreateLine", CreateLineCommand()),
            ("SprintR12_CreatePrimitive", CreatePrimitiveCommand()),
            ("SprintR12_ProfileToCAM", CreateProfileCamCommand()),
            ("SprintR12_CreatePlanar", CreatePlanarOperationCommand()),
            ("SprintR12_ManageSequence", ManageOperationSequenceCommand()),
        ]
        for name, command in commands:
            Gui.addCommand(name, command)

        command_names = [name for name, _command in commands]
        self.appendToolbar("Sprint R12 - Setup", command_names)
        self.appendMenu(["Sprint R12 CAM"], command_names)

    def GetClassName(self):
        return "Gui::PythonWorkbench"


Gui.addWorkbench(SprintR12CAMWorkbench())
