"""Abaqus/CAE GUI entry points and module toolbox buttons."""
import os

from abaqusGui import (AFXBoolKeyword, AFXComboBox, AFXDataDialog, AFXFloatKeyword,
                       AFXForm, AFXGuiCommand, AFXIntKeyword, AFXStringKeyword,
                       AFXTextField, AFXToolButton, AFXToolboxGroup, FXCheckButton, FXLabel,
                       afxCreateIcon, getAFXApp, getCurrentContext, setSwitchModuleHook)
from kernelAccess import mdb

from cmt_names import AUTO_RAMP, MOTION_STEPS, numbered_sets


TOOLS = (
    ("implicit_steps", "Generate Implicit Steps", ("Assembly",)),
    ("explicit_steps", "Generate Explicit Steps", ("Assembly",)),
    ("rename_rp", "Rename Part Reference Point", ("Part",)),
    ("create_job", "Create Model Job", ("Assembly",)),
    ("mesh_all", "Mesh All Parts", ("Part", "Assembly")),
    ("clip_bcs", "Move Clips to Targets", ("Assembly",)),
)


def dropdown(dialog, label, keyword, choices, preferred):
    box = AFXComboBox(dialog, 24, min(8, max(1, len(choices))), label, keyword, 0)
    for value in choices:
        box.appendItem(value)
    keyword.setValue(preferred if preferred in choices else next(iter(choices), ""))


class ToolForm(AFXForm):
    def __init__(self, owner, method, label):
        AFXForm.__init__(self, owner)
        self.method = method
        self.label = label
        cmd = AFXGuiCommand(self, method, "cmt_kernel")
        self.model = AFXStringKeyword(cmd, "modelName", True)
        if method in ("implicit_steps", "explicit_steps"):
            self.count = AFXIntKeyword(cmd, "count", True, 1)
        if method == "explicit_steps":
            self.increment = AFXFloatKeyword(cmd, "target", True, 1e-5)
        if method == "mesh_all":
            self.surface = AFXFloatKeyword(cmd, "surfaceSize", True, 5.0)
            self.solid = AFXFloatKeyword(cmd, "solidSize", True, 1.0)
            self.remesh = AFXBoolKeyword(cmd, "remesh", AFXBoolKeyword.TRUE_FALSE, True, False)
        if method == "clip_bcs":
            self.source = AFXStringKeyword(cmd, "source", True)
            self.target = AFXStringKeyword(cmd, "target", True)
            self.step = AFXStringKeyword(cmd, "stepName", True)
            self.amplitude = AFXStringKeyword(cmd, "amplitude", True)

    def getFirstDialog(self):
        name = getCurrentContext()["modelName"]
        self.model.setValue(name)
        self.setModal(True)
        dlg = AFXDataDialog(self, self.label, AFXDataDialog.OK | AFXDataDialog.CANCEL)
        FXLabel(dlg, "Model: " + name)
        if self.method in ("implicit_steps", "explicit_steps"):
            AFXTextField(dlg, 10, "Number of steps", self.count, 0)
        if self.method == "explicit_steps":
            AFXTextField(dlg, 12, "Mass scaling target time increment", self.increment, 0)
        if self.method == "rename_rp":
            FXLabel(dlg, "Rename the displayed part's reference point to RP_<part name>.")
        if self.method == "create_job":
            FXLabel(dlg, "Create an analysis job named " + name + ".")
        if self.method == "mesh_all":
            AFXTextField(dlg, 12, "Surface part seed size", self.surface, 0)
            AFXTextField(dlg, 12, "Solid part seed size", self.solid, 0)
            self.remesh.setValue(False)
            FXCheckButton(dlg, "Replace existing native part meshes", self.remesh, 0)
        if self.method == "clip_bcs":
            model = mdb.models[name]
            families = sorted(numbered_sets(model.rootAssembly.sets.keys()))
            steps = [key for key in model.steps.keys()
                     if type(model.steps[key]).__name__.removesuffix("Proxy") in MOTION_STEPS]
            amps = list(model.amplitudes.keys()) + [AUTO_RAMP]
            src = "CLIP" if "CLIP" in families else next(iter(families), "")
            dst = "PANEL" if "PANEL" in families and src != "PANEL" else next(
                (f for f in families if f != src), "")
            dropdown(dlg, "Move set family", self.source, families, src)
            dropdown(dlg, "Target set family", self.target, families, dst)
            dropdown(dlg, "Motion step", self.step, steps, "Step-1")
            dropdown(dlg, "Motion amplitude", self.amplitude, amps,
                     "Amp-1" if "Amp-1" in amps else AUTO_RAMP)
            FXLabel(dlg, "Pairs use matching numeric suffixes. Each offset uses the first node in each set.")
            if len(families) < 2 or not steps:
                FXLabel(dlg, "Create two numbered assembly node-set families and a motion step first.")
                dlg.getActionButton(AFXDataDialog.ID_CLICKED_OK).disable()
        return dlg


window = getAFXApp().getAFXMainWindow()
toolset = window.getPluginToolset()
icons = {}
for method, label, modules in TOOLS:
    icons[method] = afxCreateIcon(os.path.join(os.path.dirname(__file__), "icons", method + ".png"))
    toolset.registerGuiMenuButton(buttonText="Model Tools|" + label + "...",
                                  object=ToolForm(toolset, method, label), icon=icons[method],
                                  kernelInitString="import cmt_kernel", applicableModules=modules)

groups = {}


def show_module_tools(module_name):
    entries = [(key, label) for key, label, modules in TOOLS if module_name in modules]
    if not entries:
        return
    if module_name not in groups:
        group = AFXToolboxGroup(window.getModule(module_name))
        for key, label in entries:
            command = "Plug-ins->Model Tools->" + label
            target = window.getTargetFromFunction(command)
            if target is not None:
                AFXToolButton(group, "\t" + label, icons[key], target,
                              window.getSelectorFromFunction(command))
        group.create()
        groups[module_name] = group
    group = groups[module_name]
    parent = group.getParent()
    group.reparent(parent, None)
    group.show()
    parent.recalc()


setSwitchModuleHook(show_module_tools)
show_module_tools(getCurrentContext().get("moduleName"))
