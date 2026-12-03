"""Abaqus/CAE GUI registration for the STEP part importer."""

import os
from abaqusGui import i18n

from abaqusGui import (AFXDataDialog, AFXFileSelectorDialog, AFXForm, AFXGuiCommand, AFXObjectKeyword,
                       AFXSELECTFILE_DIRECTORY, AFXTextField, AFXStringKeyword, AFXToolButton,
                       AFXToolboxGroup, FXButton, FXCheckButton, FXHorizontalFrame,
                       FXLabel, FXMAPFUNC, FXScrollWindow, FXVerticalFrame,
                       LAYOUT_FILL_X, LAYOUT_FIX_HEIGHT, MKUINT, SEL_COMMAND, afxCreateIcon,
                       getAFXApp, getCurrentContext, setSwitchModuleHook, showAFXErrorDialog)


class StepFolderDialog(AFXDataDialog):
    ID_BROWSE = AFXDataDialog.ID_LAST + 1

    def __init__(self, form):
        AFXDataDialog.__init__(self, form, "Choose a STEP folder",
                               AFXDataDialog.CONTINUE | AFXDataDialog.CANCEL)
        FXMAPFUNC(self, SEL_COMMAND, self.ID_BROWSE, StepFolderDialog.onBrowse)
        row = FXHorizontalFrame(self)
        AFXTextField(row, 45, "Folder", form.folder_kw, 0)
        self.browse = FXButton(row, "Browse...", None, self, self.ID_BROWSE)
        self.folder_kw = form.folder_kw
        self.picker = AFXFileSelectorDialog(self, "Select a folder containing STEP files",
                                            form.folder_kw, None, AFXSELECTFILE_DIRECTORY)

    def onBrowse(self, sender, sel, ptr):
        current = self.folder_kw.getValue().strip().strip('"')
        if os.path.isdir(current):
            self.picker.setDirectory(current)
        self.picker.create()
        self.picker.showModal()
        return 1


class StepChecklist(AFXDataDialog):
    ID_ALL = AFXDataDialog.ID_LAST + 1
    ID_CLEAR = ID_ALL + 1
    ID_CHECK = ID_CLEAR + 1

    def __init__(self, form, directory, paths):
        AFXDataDialog.__init__(self, form, "Choose STEP files to import",
                               AFXDataDialog.OK | AFXDataDialog.CANCEL)
        FXMAPFUNC(self, SEL_COMMAND, self.ID_ALL, StepChecklist.onSelection)
        FXMAPFUNC(self, SEL_COMMAND, self.ID_CLEAR, StepChecklist.onSelection)
        FXMAPFUNC(self, SEL_COMMAND, self.ID_CHECK, StepChecklist.onSelection)
        FXLabel(self, directory)
        bar = FXHorizontalFrame(self)
        self.all_button = FXButton(bar, "Select all", None, self, self.ID_ALL)
        self.clear_button = FXButton(bar, "Clear", None, self, self.ID_CLEAR)
        self.count = FXLabel(bar, "")
        pane = FXScrollWindow(self, LAYOUT_FILL_X | LAYOUT_FIX_HEIGHT, 0, 0, 0, 260)
        rows = FXVerticalFrame(pane, LAYOUT_FILL_X)
        self.items = []
        for path in paths:
            check = FXCheckButton(rows, os.path.basename(path).replace("&", "&&"), self, self.ID_CHECK)
            check.setCheck(len(paths) == 1)
            self.items.append((path, check))
        self.getActionButton(AFXDataDialog.ID_CLICKED_OK).setText("Import")
        if not paths:
            FXLabel(self, "This folder contains no .stp or .step files.")
        self.updateCount()

    def selectedPaths(self):
        return tuple(path for path, check in self.items if check.getCheck())

    def updateCount(self):
        n = len(self.selectedPaths())
        self.count.setText("%d of %d selected" % (n, len(self.items)))
        button = self.getActionButton(AFXDataDialog.ID_CLICKED_OK)
        if n:
            button.enable()
        else:
            button.disable()

    def onSelection(self, sender, sel, ptr):
        select_all = sel == MKUINT(self.ID_ALL, SEL_COMMAND)
        if select_all or sel == MKUINT(self.ID_CLEAR, SEL_COMMAND):
            for path, check in self.items:
                check.setCheck(select_all)
        self.updateCount()
        return 1


class StepPartForm(AFXForm):
    def __init__(self, owner):
        AFXForm.__init__(self, owner)
        cmd = AFXGuiCommand(self, "import_steps", "nx_step_import")
        self.folder_kw = AFXStringKeyword(None, "folder", False)
        self.paths_kw = AFXObjectKeyword(cmd, "fileNames", True)
        self.model_kw = AFXStringKeyword(cmd, "modelName", True)

    def getFirstDialog(self):
        self.model_kw.setValue(getCurrentContext()["modelName"])
        if not self.folder_kw.getValue():
            self.folder_kw.setValue(os.getcwd())
        self.setModal(True)
        self.checklist = None
        return StepFolderDialog(self)

    def getNextDialog(self, previousDialog):
        if self.checklist is None:
            directory = self.directory()
            with os.scandir(directory) as entries:
                paths = sorted((entry.path for entry in entries
                                if entry.name.lower().endswith((".step", ".stp")) and entry.is_file()),
                               key=str.casefold)
            self.checklist = StepChecklist(self, directory, paths)
            return self.checklist

    def directory(self):
        return os.path.abspath(os.path.expanduser(self.folder_kw.getValue().strip().strip('"')))

    def doCustomChecks(self):
        if self.checklist is None:
            if not os.path.isdir(self.directory()):
                showAFXErrorDialog(getAFXApp().getAFXMainWindow(), "Choose an existing STEP folder.")
                return False
        else:
            paths = self.checklist.selectedPaths()
            if not paths:
                showAFXErrorDialog(getAFXApp().getAFXMainWindow(), "Check at least one STEP file.")
                return False
            self.paths_kw.setValue(ascii(paths))
        return True


japanese = i18n.tr("Part") == "パート"
label = "座標系付き STEP パートを読み込み" if japanese else "Import STEP Part with CSYS"
en_help = "Import each STEP file as a part and add any coordinate systems as datum features."
ja_help = "選んだ STEP ファイルを個別のパートとして読み込み、含まれる座標系をフィーチャに追加します。"
description = "\n".join((ja_help, en_help) if japanese else (en_help, ja_help))
tooltip = "\t%s\n%s\t%s" % (label, description, description)
main_window = getAFXApp().getAFXMainWindow()
toolset = main_window.getPluginToolset()
icon = afxCreateIcon(os.path.join(os.path.dirname(__file__), "step_part.png"))
options = dict(icon=icon, kernelInitString="import nx_step_import",
               applicableModules=("Part", "Assembly"))
toolset.registerGuiMenuButton(buttonText=label + "...",
                              object=StepPartForm(toolset), **options)
toolset.registerGuiToolButton(toolboxName="STEP 読み込み" if japanese else "STEP Import", buttonText=tooltip,
                              object=StepPartForm(toolset), **options)


part_button = None


def add_part_button(module_name):
    global part_button
    if module_name != "Part":
        return
    if part_button is None:
        # Reuse the menu command so the first click also initializes the kernel.
        command = ("プラグイン->" if japanese else "Plug-ins->") + label
        target = main_window.getTargetFromFunction(command)
        if target is None:
            return
        group = AFXToolboxGroup(main_window.getModule("Part"))
        part_button = AFXToolButton(group, tooltip, icon, target,
                                    main_window.getSelectorFromFunction(command))
        group.create()
    # CAE reorders its toolsets each time a module becomes active.
    group = part_button.getParent()
    toolbox = group.getParent()
    group.reparent(toolbox, None)
    group.show()
    toolbox.recalc()


setSwitchModuleHook(add_part_button)
add_part_button(getCurrentContext().get("moduleName"))
