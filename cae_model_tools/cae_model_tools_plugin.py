"""Abaqus/CAE GUI entry points and module toolbox buttons."""
import os
import re

from abaqusGui import i18n
from cmt_toolbox import toolbox_commands

from abaqusGui import (AFXBoolKeyword, AFXComboBox, AFXDataDialog, AFXFloatKeyword,
                       AFXFileSelectorDialog, AFXSELECTFILE_ANY,
                       AFXForm, AFXGuiCommand, AFXIntKeyword, AFXStringKeyword,
                       AFXTextField, AFXToolButton, AFXToolboxGroup, FXCheckButton, FXLabel,
                       FXScrollWindow, FXVerticalFrame, LAYOUT_FILL_X, LAYOUT_FIX_HEIGHT,
                       afxCreateIcon, getAFXApp, getCurrentContext, setSwitchModuleHook,
                       showAFXErrorDialog)
from kernelAccess import mdb, session
from abaqusGui import (AFXObjectKeyword, FXButton, FXHorizontalFrame, FXMAPFUNC, MKUINT, SEL_COMMAND)
from abaqusGui import FXMatrix, MATRIX_BY_COLUMNS
from abaqusConstants import TIME

from cmt_names import AUTO_RAMP, MOTION_STEPS, NO_CSYS, NO_SET, RESULT_COMPONENTS, bc_link_choices, numbered_sets
from cmt_names import BC_COMPONENTS, KEEP_CURRENT, PART_SPACES, PART_TYPES, bc_copy_group, bc_copy_fields, bc_csys_candidates
from cmt_names import COMBINED, GLOBAL_FRAME, PER_SET, natural_key, result_frames
import base64
import json
import zlib


# The launcher can report ja_JP even when CAE loads its English interface.
JAPANESE = i18n.tr("Part") == "パート"
TOOLS = toolbox_commands(JAPANESE)
MENU = "モデルツール" if JAPANESE else "Model Tools"
PLUGINS = "プラグイン" if JAPANESE else "Plug-ins"
REFERENCE_POINT = "ツール->参照点" if JAPANESE else "Tools->Reference Point"


def dropdown(dialog, label, keyword, choices, preferred, width=24):
    box = AFXComboBox(dialog, width, min(8, max(1, len(choices))), label, keyword, 0)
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
        if method in ("implicit_steps", "explicit_steps", "empty_sets", "empty_bcs"):
            self.count = AFXIntKeyword(cmd, "count", True, 1)
        if method in ("empty_sets", "empty_bcs"):
            default_name = "WS_BASE" if method == "empty_sets" else "WS_BC"
            self.base = AFXStringKeyword(cmd, "baseName", True, default_name)
        if method == "empty_sets":
            self.link_rps = AFXBoolKeyword(cmd, "linkRPs", AFXBoolKeyword.TRUE_FALSE, True, False)
        if method == "empty_bcs":
            self.step = AFXStringKeyword(cmd, "stepName", True)
            self.set_link = AFXStringKeyword(cmd, "setLink", True, NO_SET)
            self.csys_link = AFXStringKeyword(cmd, "csysLink", True, NO_CSYS)
            self.fill_links = AFXBoolKeyword(cmd, "fillExisting", AFXBoolKeyword.TRUE_FALSE, True, False)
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
        if self.method in ("empty_sets", "empty_bcs"):
            AFXTextField(dlg, 24, "Base name", self.base, 0)
            count_label = "Number of sets" if self.method == "empty_sets" else "Number of BCs"
            AFXTextField(dlg, 10, count_label, self.count, 0)
            FXLabel(dlg, "Numbering starts at 1.")
        if self.method == "empty_sets":
            self.link_rps.setValue(False)
            FXCheckButton(dlg, "Link matching reference points (RP_<set name>)", self.link_rps, 0)
            FXLabel(dlg, "BODY_1 uses RP_BODY_1. Existing empty sets can be filled.")
        if self.method == "empty_bcs":
            dropdown(dlg, "Creation step", self.step, list(mdb.models[name].steps.keys()),
                     getCurrentContext().get("stepName") or "Initial")
            sets, systems = bc_link_choices(mdb.models[name])
            dropdown(dlg, "Assembly set", self.set_link, [NO_SET] + sorted(sets), NO_SET, 48)
            dropdown(dlg, "Local CSYS", self.csys_link, [NO_CSYS] + sorted(systems), NO_CSYS, 48)
            FXLabel(dlg, "Numbered matches the BC suffix. Shared uses one selection for every BC.")
            self.fill_links.setValue(False)
            FXCheckButton(dlg, "Fill missing links on existing suppressed blank BCs", self.fill_links, 0)
            FXLabel(dlg, "New BCs start suppressed with all six components unset.")
        if self.method in ("implicit_steps", "explicit_steps"):
            AFXTextField(dlg, 10, "Number of steps", self.count, 0)
        if self.method == "explicit_steps":
            AFXTextField(dlg, 12, "Mass scaling target time increment", self.increment, 0)
        if self.method == "create_job":
            FXLabel(dlg, "Create an analysis job named " + name + ".")
        if self.method == "friction_properties":
            FXLabel(dlg, "Create F03 (0.3), F07 (0.7) and F09 (0.9) using isotropic penalty friction.")
            FXLabel(dlg, "Normal behavior is hard contact with separation allowed. Existing names are skipped.")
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


def bc_text(english, japanese):
    return japanese if JAPANESE else english


class BCCopyDialog(AFXDataDialog):
    def __init__(self, form, model):
        AFXDataDialog.__init__(self, form, form.label, AFXDataDialog.OK | AFXDataDialog.CANCEL)
        self.form = form
        self.model = model
        steps = list(model.steps.keys())
        preferred = getCurrentContext().get("stepName")
        if preferred not in steps or not model.steps[preferred].boundaryConditionStates.keys():
            preferred = next((s for s in steps if model.steps[s].boundaryConditionStates.keys()), steps[0])
        dropdown(self, bc_text("Step", "ステップ"), form.step, steps, preferred)
        self.sources = AFXComboBox(self, 32, 8, bc_text("Copy from", "コピー元"), form.source, 0)
        FXLabel(self, bc_text("Copy to (check one or more BCs)", "コピー先（複数選択可）"))
        panel = FXScrollWindow(self, LAYOUT_FILL_X | LAYOUT_FIX_HEIGHT, 0, 0, 0, 200)
        rows = FXVerticalFrame(panel, LAYOUT_FILL_X)
        self.checks = {}
        for name in sorted(model.boundaryConditions.keys(), key=natural_key):
            suffix = bc_text(" (suppressed)", "（抑制中）") if model.boundaryConditions[name].suppressed else ""
            self.checks[name] = FXCheckButton(rows, name.replace("&", "&&") + suffix)
        FXLabel(self, bc_text("Properties to copy", "コピーする項目"))
        grid = FXMatrix(self, 3, MATRIX_BY_COLUMNS | LAYOUT_FILL_X)
        labels = {
            "region": bc_text("Region / set", "領域・セット"),
            "localCsys": bc_text("Coordinate system", "座標系"),
            "amplitude": bc_text("Amplitude", "振幅"),
            "distribution": bc_text("Distribution and field", "分布と場"),
            "fixed": bc_text("Fixed at current value", "現在の値に固定"),
            "dof": bc_text("Temperature DOFs", "温度自由度"),
            "buckleCase": bc_text("Buckling case", "座屈ケース"),
            "magnitude": bc_text("Magnitude", "大きさ"),
        }
        components = dict.fromkeys(k for keys in BC_COMPONENTS.values() for k in keys)
        self.property_checks = {k: FXCheckButton(grid, labels.get(k, k.upper())) for k in
                                ("region", "localCsys", *components, "amplitude", "distribution", "fixed",
                                 "dof", "buckleCase")}
        self.frames = AFXComboBox(self, 40, 6, bc_text("Source CSYS owner", "コピー元の座標系"),
                                  form.frame, 0)
        self.choose_frame = bc_text("Choose the source frame", "コピー元の座標系を選択")
        self.message = FXLabel(self, "")
        self.last_step = self.last_source = None
        self.refreshChoices()

    def refreshChoices(self):
        step = self.form.step.getValue()
        if step != self.last_step:
            self.last_step = step
            self.last_source = None
            states = self.model.steps[step].boundaryConditionStates
            bcs = self.model.boundaryConditions
            self.groups = {name: bc_copy_group(bcs[name], states[name]) for name in self.checks if name in states}
            sources = [name for name, group in self.groups.items() if group and not bcs[name].suppressed]
            previous = self.form.source.getValue()
            self.sources.clearItems()
            for name in sources:
                self.sources.appendItem(name)
            self.form.source.setValue(previous if previous in sources else next(iter(sources), ""))
        source = self.form.source.getValue()
        if source != self.last_source:
            self.last_source = source
            group = self.groups.get(source)
            self.targets = [name for name in self.checks if group and self.groups.get(name) == group and name != source]
            for name, check in self.checks.items():
                check.setCheck(False)
                if name in self.targets:
                    check.show()
                else:
                    check.hide()
            if not self.targets:
                msg = bc_text("Choose a step and source with at least one compatible target.",
                              "対応するコピー先があるステップとコピー元を選んでください。")
            else:
                msg = bc_text("Region and coordinate system apply to the BC in every step.",
                              "領域と座標系の変更は、この境界条件の全ステップに適用されます。")
            bc = self.model.boundaryConditions[source] if group else None
            self.fields = bc_copy_fields(bc, self.model.steps[step].boundaryConditionStates[source], group) if group else []
            for key, check in self.property_checks.items():
                check.setCheck(False)
                if key in self.fields:
                    check.show()
                else:
                    check.hide()
            self.frame_options = None
            self.form.frame.setValue("")
            self.frames.hide()
            self.message.setText(msg)
            self.recalc()
        button = self.getActionButton(AFXDataDialog.ID_CLICKED_OK)
        copy_frame = "localCsys" in self.fields and self.property_checks["localCsys"].getCheck()
        if copy_frame and self.frame_options is None:
            ref = self.model.boundaryConditions[source].localCsys
            self.frame_options = bc_csys_candidates(self.model, ref) if isinstance(ref, int) else {}
            self.frames.clearItems()
            if len(self.frame_options) > 1:
                for item in [self.choose_frame] + sorted(self.frame_options, key=natural_key):
                    self.frames.appendItem(item)
                self.form.frame.setValue(self.choose_frame)
        ambiguous = copy_frame and len(self.frame_options) > 1
        if ambiguous:
            self.frames.show()
        else:
            self.frames.hide()
        self.selected_fields = tuple(k for k in self.fields if self.property_checks[k].getCheck())
        ready = not ambiguous or self.form.frame.getValue() in self.frame_options
        if ready and self.selected_fields and any(self.checks[name].getCheck() for name in self.targets):
            button.enable()
        else:
            button.disable()

    def processUpdates(self):
        self.refreshChoices()


class BCCopyForm(AFXForm):
    def __init__(self, owner, method, label):
        AFXForm.__init__(self, owner)
        self.label = label
        cmd = AFXGuiCommand(self, method, "cmt_kernel")
        self.model = AFXStringKeyword(cmd, "modelName", True)
        self.step = AFXStringKeyword(cmd, "stepName", True)
        self.source = AFXStringKeyword(cmd, "sourceName", True)
        self.names = AFXObjectKeyword(cmd, "targetNames", True)
        self.properties = AFXObjectKeyword(cmd, "properties", True)
        self.frame = AFXStringKeyword(cmd, "csysChoice", False)

    def getFirstDialog(self):
        self.setModal(True)
        name = getCurrentContext()["modelName"]
        self.model.setValue(name)
        self.dialog = BCCopyDialog(self, mdb.models[name])
        return self.dialog

    def doCustomChecks(self):
        self.dialog.refreshChoices()
        selected = tuple(n for n in self.dialog.targets if self.dialog.checks[n].getCheck())
        if not selected or not self.dialog.selected_fields:
            return False
        self.properties.setValue(ascii(self.dialog.selected_fields))
        self.names.setValue(ascii(selected))
        return True


class PartEditDialog(AFXDataDialog):
    ID_ALL = AFXDataDialog.ID_LAST + 1
    ID_CLEAR = ID_ALL + 1

    def __init__(self, form, model):
        AFXDataDialog.__init__(self, form, form.label, AFXDataDialog.OK | AFXDataDialog.CANCEL)
        FXMAPFUNC(self, SEL_COMMAND, self.ID_ALL, PartEditDialog.selectParts)
        FXMAPFUNC(self, SEL_COMMAND, self.ID_CLEAR, PartEditDialog.selectParts)
        FXLabel(self, "Parts in " + form.model.getValue())
        bar = FXHorizontalFrame(self)
        FXButton(bar, "Select all", None, self, self.ID_ALL)
        FXButton(bar, "Clear", None, self, self.ID_CLEAR)
        panel = FXScrollWindow(self, LAYOUT_FILL_X | LAYOUT_FIX_HEIGHT, 0, 0, 0, 225)
        rows = FXVerticalFrame(panel, LAYOUT_FILL_X)
        labels = {value: key for key, value in {**PART_TYPES, **PART_SPACES}.items()}
        labels["ANALYTIC_RIGID_SURFACE"] = "Analytical rigid"
        self.items = []
        for name in sorted(model.parts.keys(), key=str.casefold):
            part = model.parts[name]
            kind, space = str(part.type), str(part.space)
            text = "%s  (%s, %s)" % (name, labels.get(kind, kind), labels.get(space, space))
            self.items.append((name, FXCheckButton(rows, text.replace("&", "&&"))))
        dropdown(self, "Type", form.kind, [KEEP_CURRENT] + list(PART_TYPES), KEEP_CURRENT)
        dropdown(self, "Modeling space", form.space, [KEEP_CURRENT] + list(PART_SPACES), KEEP_CURRENT)
        FXCheckButton(self, "Include meshed parts (CAE may remove their meshes)", form.allow_mesh_loss, 0)
        if not self.items:
            FXLabel(self, "Create or import parts in this model first.")
            self.getActionButton(AFXDataDialog.ID_CLICKED_OK).disable()

    def selectParts(self, sender, sel, ptr):
        for name, check in self.items:
            check.setCheck(sel == MKUINT(self.ID_ALL, SEL_COMMAND))
        return 1


class PartEditForm(AFXForm):
    def __init__(self, owner, method, label):
        AFXForm.__init__(self, owner)
        self.label = label
        cmd = AFXGuiCommand(self, method, "cmt_kernel")
        self.model = AFXStringKeyword(cmd, "modelName", True)
        self.names = AFXObjectKeyword(cmd, "partNames", True)
        self.kind = AFXStringKeyword(cmd, "partType", True, KEEP_CURRENT)
        self.space = AFXStringKeyword(cmd, "modelingSpace", True, KEEP_CURRENT)
        self.allow_mesh_loss = AFXBoolKeyword(cmd, "allowMeshLoss", AFXBoolKeyword.TRUE_FALSE, True, False)

    def getFirstDialog(self):
        self.setModal(True)
        name = getCurrentContext()["modelName"]
        self.model.setValue(name)
        self.allow_mesh_loss.setValue(False)
        self.dialog = PartEditDialog(self, mdb.models[name])
        return self.dialog

    def doCustomChecks(self):
        names = tuple(name for name, check in self.dialog.items if check.getCheck())
        if not names or self.kind.getValue() == self.space.getValue() == KEEP_CURRENT:
            showAFXErrorDialog(getAFXApp().getAFXMainWindow(),
                               "Check at least one part and choose a type or modeling space.")
            return False
        self.names.setValue(ascii(names))
        return True


class LibraryForm(AFXForm):
    def __init__(self, owner, method, label):
        AFXForm.__init__(self, owner)
        self.label = label
        cmd = AFXGuiCommand(self, method, "cmt_kernel")
        self.model = AFXStringKeyword(cmd, "modelName", True)
        self.selection = AFXStringKeyword(cmd, "selection", True)

    def getFirstDialog(self):
        # Read the same provider and active selection as the native Property tab.
        from matG_MaterialLibrary import tab
        self.setModal(True)
        self.model.setValue(getCurrentContext()["modelName"])
        self.selection.setValue("")
        self.items = []
        self.library = tab.getActiveLibrary()
        dlg = AFXDataDialog(self, self.label, AFXDataDialog.OK | AFXDataDialog.CANCEL)
        FXLabel(dlg, "Model: " + self.model.getValue())
        if self.library is not None:
            FXLabel(dlg, "Material library: " + self.library.getLibraryName())
            rows = self.library.getAllMaterials(".*")
            if rows:
                FXLabel(dlg, "Check materials to create matching homogeneous solid sections.")
                panel = FXScrollWindow(dlg, LAYOUT_FILL_X | LAYOUT_FIX_HEIGHT, 0, 0, 0, 230)
                group = FXVerticalFrame(panel, LAYOUT_FILL_X)
                for row in rows:
                    name = self.library.getNameFromRow(row)
                    check = FXCheckButton(group, name.replace("&", "&&"))
                    self.items.append((check, name, row))
        if not self.items:
            FXLabel(dlg, "Select a populated library on the Material Library tab, then reopen this tool.")
            dlg.getActionButton(AFXDataDialog.ID_CLICKED_OK).disable()
        return dlg

    def doCustomChecks(self):
        entries = []
        for check, name, row in self.items:
            if check.getCheck():
                data = self.library.getData(self.library.getIdFromRow(row))
                entries.append((name, data.get("version", "6.7"), data["Data"]))
        if not entries:
            showAFXErrorDialog(getAFXApp().getAFXMainWindow(), "Check at least one material.")
            return False
        # Material tables may be large and contain quotes or multiline descriptions.
        payload = zlib.compress(json.dumps(entries).encode("utf-8"))
        self.selection.setValue(base64.b64encode(payload).decode("ascii"))
        return True


_last_axes = {}


class ResultForm(AFXForm):
    def __init__(self, owner, method, label):
        AFXForm.__init__(self, owner)
        self.label = label
        self.export = method == "export_ur"
        cmd = AFXGuiCommand(self, method, "cmt_results")
        self.odb = AFXStringKeyword(cmd, "odbName", True)
        self.step = AFXStringKeyword(cmd, "stepName", True)
        self.regions = AFXObjectKeyword(cmd, "nodeSet", True)
        self.mode = AFXStringKeyword(cmd, "mode", True, PER_SET)
        self.x_frame = AFXStringKeyword(cmd, "xFrame", True, GLOBAL_FRAME)
        self.y_frame = AFXStringKeyword(cmd, "yFrame", True, GLOBAL_FRAME)
        self.x = AFXStringKeyword(cmd, "xComponent", True, "U2")
        self.y = AFXStringKeyword(cmd, "yComponent", True, "RF2")
        self.invert_x = AFXBoolKeyword(cmd, "invertX", AFXBoolKeyword.TRUE_FALSE, True, False)
        self.invert_y = AFXBoolKeyword(cmd, "invertY", AFXBoolKeyword.TRUE_FALSE, True, False)
        if self.export:
            self.group_sets = AFXBoolKeyword(cmd, "groupSets", AFXBoolKeyword.TRUE_FALSE, True, True)
            self.transpose = AFXBoolKeyword(cmd, "transpose", AFXBoolKeyword.TRUE_FALSE, True, False)
            self.interval = AFXFloatKeyword(cmd, "interval", True, 1.0)
            self.filename = AFXStringKeyword(cmd, "filename", True)

    def getFirstDialog(self):
        self.setModal(True)
        self.checks = []
        vp = session.viewports[getCurrentContext()["viewportName"]]
        odb_name = vp.odbDisplay.name
        keys = list(session.odbs.keys())
        if odb_name not in keys and len(keys) == 1:
            odb_name = keys[0]
        action = AFXDataDialog.CONTINUE if self.export else AFXDataDialog.OK
        if odb_name not in keys:
            dlg = AFXDataDialog(self, self.label, AFXDataDialog.CANCEL)
            FXLabel(dlg, "Display the desired ODB in this viewport, then reopen this tool.")
            return dlg
        self.odb.setValue(odb_name)
        odb = session.odbs[odb_name]
        assembly = odb.rootAssembly
        sets = ["Assembly / " + s for s in sorted(assembly.nodeSets.keys(), key=natural_key)]
        for key in sorted(assembly.instances.keys(), key=natural_key):
            sets.extend("Instance / %s / %s" % (key, s)
                        for s in sorted(assembly.instances[key].nodeSets.keys(), key=natural_key))
        steps = [s for s in odb.steps.keys() if odb.steps[s].domain == TIME]
        if not steps or not sets:
            dlg = AFXDataDialog(self, self.label, AFXDataDialog.CANCEL)
            FXLabel(dlg, "This ODB needs a time-domain step and a node set.")
            return dlg
        dlg = AFXDataDialog(self, self.label, action | AFXDataDialog.CANCEL)
        FXLabel(dlg, "ODB: " + odb_name)
        step, selected, x, y, xf, yf, mode, ix, iy = _last_axes.get(
            odb_name, (steps[0], (), "U2", "RF2", GLOBAL_FRAME, GLOBAL_FRAME, PER_SET, False, False))
        self.invert_x.setValue(ix)
        self.invert_y.setValue(iy)
        dropdown(dlg, "Step", self.step, sorted(steps, key=natural_key), step)
        FXLabel(dlg, "Check reference-point sets or other node sets")
        panel = FXScrollWindow(dlg, LAYOUT_FILL_X | LAYOUT_FIX_HEIGHT, 0, 0, 0, 160)
        rows = FXVerticalFrame(panel, LAYOUT_FILL_X)
        for name in sets:
            check = FXCheckButton(rows, name.replace("&", "&&"))
            check.setCheck(name in selected or len(sets) == 1)
            self.checks.append((name, check))
        dropdown(dlg, "Curves", self.mode, [PER_SET, COMBINED], mode)
        frames = [GLOBAL_FRAME] + sorted(result_frames(session, odb_name), key=natural_key)
        for title, comp, csys, value, frame, invert in (
                ("X", self.x, self.x_frame, x, xf, self.invert_x),
                ("Y", self.y, self.y_frame, y, yf, self.invert_y)):
            row = FXHorizontalFrame(dlg)
            dropdown(row, title + " axis", comp, RESULT_COMPONENTS, value, 6)
            dropdown(row, "Frame", csys, frames, frame, 39)
            FXCheckButton(row, "Invert " + title, invert, 0)
        FXLabel(dlg, "1/2/3 select the frame's X/Y/Z directions. Local axes are held fixed.")
        FXLabel(dlg, "UR angles on either axis are in degrees.")
        FXLabel(dlg, "Combined uses unique nodes: mean U/UR and total RF/RM.")
        if self.export:
            AFXTextField(dlg, 12, "X interval (X-axis units)", self.interval, 0)
            FXCheckButton(dlg, "Group X/Y columns by node set", self.group_sets, 0)
            FXCheckButton(dlg, "Transpose samples (one sample per column)", self.transpose, 0)
            FXLabel(dlg, "X interval uses the selected units: model length for U, degrees for UR,")
            FXLabel(dlg, "model force for RF, and force times length for RM.")
        return dlg

    def doCustomChecks(self):
        self.selected = tuple(name for name, check in self.checks if check.getCheck())
        if not self.selected:
            showAFXErrorDialog(getAFXApp().getAFXMainWindow(), "Check at least one node set.")
            return False
        self.regions.setValue(ascii(self.selected))
        return True

    def getNextDialog(self, previousDialog):
        if self.export:
            basename = os.path.splitext(os.path.basename(self.odb.getValue()))[0]
            source = re.sub(r'[^\w.-]+', '_', self.selected[0].split(" / ")[-1])[:48]
            if len(self.selected) > 1:
                source += "_plus_%d" % (len(self.selected) - 1)
            self.filename.setValue(os.path.abspath("%s_%s_%s_vs_%s.xlsx" %
                                   (basename, source, self.y.getValue(), self.x.getValue())))
            picker = AFXFileSelectorDialog(self, "Save sampled curve", self.filename, None,
                                           AFXSELECTFILE_ANY, "Excel workbook (*.xlsx)")
            picker.setFilename(self.filename.getValue())
            return picker

    def doCustomTasks(self):
        _last_axes[self.odb.getValue()] = (self.step.getValue(), self.selected,
                                           self.x.getValue(), self.y.getValue(), self.x_frame.getValue(),
                                           self.y_frame.getValue(), self.mode.getValue(),
                                           self.invert_x.getValue(), self.invert_y.getValue())


window = getAFXApp().getAFXMainWindow()
toolset = window.getPluginToolset()
icons = {}
for method, label, description, modules in TOOLS:
    icons[method] = afxCreateIcon(os.path.join(os.path.dirname(__file__), "icons", method + ".png"))
    if method == "create_rp":
        continue  # The toolbox button uses the existing Tools menu command.
    if method == "rename_rp":
        toolset.registerKernelMenuButton(buttonText=MENU + "|" + label,
                                         moduleName="cmt_kernel", functionName="rename_rp()",
                                         icon=icons[method], description=description, applicableModules=modules)
        continue
    result_tool = "Visualization" in modules
    form_type = ResultForm if result_tool else ToolForm
    if method == "library_sections":
        form_type = LibraryForm
    elif method == "copy_bcs":
        form_type = BCCopyForm
    elif method == "edit_parts":
        form_type = PartEditForm
    toolset.registerGuiMenuButton(buttonText=MENU + "|" + label + "...",
                                  object=form_type(toolset, method, label), icon=icons[method], description=description,
                                  kernelInitString="import cmt_results" if result_tool else "import cmt_kernel",
                                  applicableModules=modules)

groups = {}


def show_module_tools(module_name):
    entries = [(key, label, description) for key, label, description, modules in TOOLS if module_name in modules]
    if not entries:
        return
    if module_name not in groups:
        group = AFXToolboxGroup(window.getModule(module_name))
        for key, label, description in entries:
            command = "->".join((PLUGINS, MENU, label))
            if key == "create_rp":
                command = REFERENCE_POINT
            target = window.getTargetFromFunction(command)
            if target is not None:
                AFXToolButton(group, "\t%s\n%s\t%s" % (label, description, description), icons[key], target,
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
