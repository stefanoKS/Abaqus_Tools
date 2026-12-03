"""Abaqus/CAE kernel commands for the model preparation toolbox."""
import base64
from contextlib import contextmanager, redirect_stdout
from io import StringIO
import json
import math
import zlib
from uuid import uuid4

from abaqus import mdb, session
import abaqusConstants
from abaqusConstants import (ANALYSIS, AT_BEGINNING, BELOW_MIN, CREATED, DEFAULT, DIFFERENCE, FRACTION, HARD, ISOTROPIC,
                             MODEL, ODB, PENALTY,
                             OFF, ON, PERCENTAGE, PRESELECT, RAMP, SEMI_AUTOMATIC, SET,
                             SINGLE, STEP, UNSET, UNSYMMETRIC, MODIFIED)
import assembly
import interaction
import job
import load
import mesh
import step

from cmt_names import AUTO_RAMP, MOTION_STEPS, NO_CSYS, NO_SET, bc_link_choices, numbered_sets
from cmt_names import BC_COMPONENTS, KEEP_CURRENT, PART_SPACES, PART_TYPES, bc_copy_group, bc_copy_fields, bc_csys_candidates


def edit_parts(modelName, partNames, partType=KEEP_CURRENT, modelingSpace=KEEP_CURRENT, allowMeshLoss=False):
    if not partNames or partType == modelingSpace == KEEP_CURRENT:
        raise ValueError("Choose parts and a target type or modeling space.")
    targets = {}
    if partType != KEEP_CURRENT:
        targets["type"] = getattr(abaqusConstants, PART_TYPES[partType])
    if modelingSpace != KEEP_CURRENT:
        targets["space"] = getattr(abaqusConstants, PART_SPACES[modelingSpace])

    model = mdb.models[modelName]
    names = dict.fromkeys(partNames)
    meshed_instances = set()
    if not allowMeshLoss:
        for instance in model.rootAssembly.instances.values():
            if getattr(instance, "partName", None) in names and instance.dependent == OFF and len(instance.nodes):
                meshed_instances.add(instance.partName)
    changed, matched, issues = [], [], []
    for name in names:
        try:
            part = model.parts[name]
            edits = {key: value for key, value in targets.items() if getattr(part, key) != value}
            if not edits:
                matched.append(name)
                continue
            if not allowMeshLoss and (len(part.nodes) or name in meshed_instances):
                issues.append(name + ": skipped to preserve the existing mesh.")
                continue
            part.setValues(**edits)
            changed.append(name)
        except Exception as error:
            issues.append("%s: %s" % (name, error))
    summary = "Part edits: %d changed, %d already matched, %d skipped or rejected." % (
        len(changed), len(matched), len(issues))
    print(summary)
    if changed:
        print("Changed: " + ", ".join(changed))
    if issues:
        print("\n".join(issues))
        raise ValueError("\n".join([summary] + issues[:8] +
                                  (["See the message area for the complete list."] if len(issues) > 8 else [])))


def _missing_numbered_names(baseName, count, existing_names):
    base = baseName.strip()
    if not base or count < 1:
        raise ValueError("Enter a base name and a positive count.")
    existing = {name.casefold() for name in existing_names}
    names = ["%s_%d" % (base, i) for i in range(1, count + 1)]
    return [name for name in names if name.casefold() not in existing]


def _link_numbered_rps(model, base, count, missing):
    assembly = model.rootAssembly
    prefix = ("RP_" + base).casefold()
    matches = {}

    def collect(owner, points, location):
        for key in points.keys():
            feature_name = owner.featuresById[key].name
            family, _, suffix = feature_name.rpartition("_")
            if family.casefold() == prefix and suffix.isdecimal():
                matches.setdefault(int(suffix), []).append((location + "/" + feature_name, points[key]))

    collect(assembly, assembly.referencePoints, "Assembly")
    for name in assembly.instances.keys():
        instance = assembly.instances[name]
        part_name = getattr(instance, "partName", None)
        if part_name and part_name in model.parts and not assembly.features[name].isSuppressed():
            collect(model.parts[part_name], instance.referencePoints, name)

    existing = {name.casefold(): name for name in assembly.sets.keys()}
    member_types = ("referencePoints", "vertices", "edges", "faces", "cells", "nodes", "elements",
                    "skinFaces", "skinEdges", "stringerEdges")
    plan, issues = [], []
    for index in range(1, count + 1):
        name = "%s_%d" % (base, index)
        if name not in missing:
            name = existing.get(name.casefold())
            if name is None or any(len(getattr(assembly.sets[name], attr, ())) for attr in member_types):
                continue
        candidates = matches.get(index, [])
        if not candidates:
            issues.append("%s: missing RP_%s_%d" % (name, base, index))
        elif len(candidates) > 1:
            issues.append("%s: multiple matches (%s)" % (name, ", ".join(path for path, rp in candidates)))
        else:
            plan.append((name, candidates[0][1]))
    if issues:
        raise ValueError("Resolve these reference points before linking sets:\n" + "\n".join(issues))
    for name, rp in plan:
        # Editing the existing name keeps BCs and other consumers attached to the set.
        assembly.Set(name=name, referencePoints=(rp,))
    print("Linked %d assembly sets to reference points. Kept %d existing sets." %
          (len(plan), count - len(plan)))


def empty_sets(modelName, baseName, count, linkRPs=False):
    model = mdb.models[modelName]
    assembly = model.rootAssembly
    missing = _missing_numbered_names(baseName, count, assembly.allSets.keys())
    if linkRPs:
        _link_numbered_rps(model, baseName.strip(), count, set(missing))
        return
    if missing:
        existing = {name.casefold() for name in assembly.allSets.keys()}
        seed_name = "CMT-Temporary-Set"
        while seed_name.casefold() in existing:
            seed_name += "X"
        created = []
        point = assembly.ReferencePoint(point=(0.0, 0.0, 0.0))
        point_name = point.name
        try:
            seed = assembly.Set(name=seed_name, referencePoints=(assembly.referencePoints[point.id],))
            # CAE requires an entity for Set(), but accepts an empty Boolean difference.
            for name in missing:
                assembly.SetByBoolean(name=name, sets=(seed, seed), operation=DIFFERENCE)
                created.append(name)
        except Exception:
            for name in created:
                del assembly.sets[name]
            raise
        finally:
            if seed_name in assembly.sets:
                del assembly.sets[seed_name]
            assembly.deleteFeatures((point_name,))
    print("Created %d empty assembly sets. Kept %d existing sets." %
          (len(missing), count - len(missing)))


def _link_target(options, choice, index):
    if choice not in options:
        raise ValueError("Selection is no longer available: %s. Reopen the dialog." % choice)
    slots = options[choice]
    matches = slots.get(None) or slots.get(index, [])
    if not matches:
        raise ValueError("%s has no match for station %d." % (choice, index))
    if len(matches) > 1:
        raise ValueError("%s has multiple matches for station %d. Choose a unique series "
                         "or an explicit shared target." % (choice, index))
    return matches[0]


def _blank_in_step(model, name, stepName):
    bc = model.boundaryConditions[name]
    if type(bc).__name__ != "DisplacementBC" or not bc.suppressed:
        return False
    states = model.steps[stepName].boundaryConditionStates
    if name not in states or states[name].status != CREATED:
        return False
    for step in model.steps.values():
        if name in step.boundaryConditionStates and step.boundaryConditionStates[name].status == MODIFIED:
            return False
    # CAE exposes component states on a resumed BC only.
    bc.resume()
    try:
        state = states[name]
        return all(getattr(state, component + "State") == UNSET
                   for component in ("u1", "u2", "u3", "ur1", "ur2", "ur3"))
    finally:
        bc.suppress()


def empty_bcs(modelName, baseName, count, stepName, setLink=NO_SET, csysLink=NO_CSYS, fillExisting=False):
    model = mdb.models[modelName]
    if stepName not in model.steps:
        raise ValueError("Choose an existing creation step.")
    bcs = model.boundaryConditions
    missing = set(_missing_numbered_names(baseName, count, bcs.keys()))
    assembly = model.rootAssembly
    linking = setLink != NO_SET or csysLink != NO_CSYS
    sets, systems = bc_link_choices(model) if linking else ({}, {})
    old_names = {name.casefold(): name for name in bcs.keys()}
    plan = []
    for index in range(1, count + 1):
        name = "%s_%d" % (baseName.strip(), index)
        need_set, need_csys = setLink != NO_SET, csysLink != NO_CSYS
        if name not in missing:
            name = old_names[name.casefold()]
            if not (fillExisting and linking and _blank_in_step(model, name, stepName)):
                continue
            need_set = need_set and not bcs[name].region[0]
            need_csys = need_csys and bcs[name].localCsys is None
            if not (need_set or need_csys):
                continue
        links = {}
        if need_set:
            links["region"] = assembly.sets[_link_target(sets, setLink, index)]
        if need_csys:
            instance, key = _link_target(systems, csysLink, index)
            owner = assembly.instances[instance] if instance else assembly
            links["localCsys"] = owner.datums[key]
        plan.append((name, links))

    created = []
    updated = []
    try:
        for name, links in plan:
            if name in missing:
                links.setdefault("region", ())
                bc = model.DisplacementBC(name=name, createStepName=stepName, **links)
                created.append(name)
                bc.suppress()
            else:
                bc = bcs[name]
                bc.resume()
                try:
                    bc.setValues(**links)
                    updated.append(name)
                finally:
                    bc.suppress()
    except Exception:
        for name in reversed(created):
            del bcs[name]
        if updated:
            print("Links already filled on existing BCs: " + ", ".join(updated))
        raise
    print("Created %d BCs in %s, filled links on %d, and skipped %d." %
          (len(created), stepName, len(updated), count - len(plan)))


@contextmanager
def _editable_bc(bc):
    suppressed = bc.suppressed
    if suppressed:
        bc.resume()
    try:
        yield
    finally:
        if suppressed:
            bc.suppress()


def _bc_definition(bc):
    return {key: getattr(bc, key) for key in ("distributionType", "fieldName", "fixed")
            if hasattr(bc, key)}


def _bc_region(assembly, bc):
    name, *owners, _space, _region_type, internal = bc.region
    if not name:
        raise ValueError("%s has no assigned region to copy." % bc.name)
    if len(owners) == 1 and owners[0] == "Assembly":
        owner = assembly
    elif len(owners) == 2 and owners[-1] in assembly.instances:
        owner = assembly.instances[owners[-1]]
    else:
        raise ValueError("Cannot resolve the owner of region %s on %s." % (name, bc.name))
    sets = owner.allInternalSets if internal else owner.sets
    if name not in sets:
        raise ValueError("Cannot find region %s for %s." % (name, bc.name))
    return sets[name]


def _bc_csys(model, source, choice):
    frame = source.localCsys
    if frame is None or type(frame).__name__ == "DatumCsys":
        return frame
    candidates = bc_csys_candidates(model, frame)
    if choice and choice in candidates:
        return candidates[choice]
    if not choice and len(candidates) == 1:
        return next(iter(candidates.values()))
    raise ValueError("Select the source coordinate system's exact assembly or instance owner.")


def _bc_values(bc, state, group, selected):
    kind = group[0]
    values = {}
    for key in (*BC_COMPONENTS[kind], "amplitude"):
        if key not in selected:
            continue
        flag = str(getattr(state, key + "State"))
        if flag not in ("SET", "UNCHANGED", "UNSET", "FREED"):
            raise ValueError("Unsupported %s state for %s: %s" % (key, bc.name, flag))
        value = getattr(state, key)
        active = flag in ("SET", "UNCHANGED") and (key != "amplitude" or bool(value))
        values[key] = value if active else UNSET
    if "dof" in selected:
        values["dof"] = tuple(state.dof)
    if "buckleCase" in selected:
        values["buckleCase"] = state.buckleCase
    if "distribution" in selected:
        values.update(distributionType=bc.distributionType, fieldName=bc.fieldName)
    if "fixed" in selected:
        values["fixed"] = bc.fixed
    return values


def copy_bcs(modelName, stepName, sourceName, targetNames, properties=None, csysChoice=""):
    model = mdb.models[modelName]
    bcs = model.boundaryConditions
    names = tuple(dict.fromkeys(targetNames))
    if not names or sourceName in names:
        raise ValueError("Choose at least one target different from the source BC.")
    states = model.steps[stepName].boundaryConditionStates
    source = bcs[sourceName]
    group = bc_copy_group(source, states[sourceName]) if sourceName in states else None
    if not group or source.suppressed:
        raise ValueError("Choose an active, supported source BC in the selected step.")
    available = set(bc_copy_fields(source, states[sourceName], group))
    selected = available - {"region", "localCsys"} if properties is None else set(properties)
    if not selected or not selected.issubset(available):
        raise ValueError("Choose at least one applicable property of the source BC.")
    wanted = _bc_values(source, states[sourceName], group, selected)
    region = _bc_region(model.rootAssembly, source) if "region" in selected else None
    frame = _bc_csys(model, source, csysChoice) if "localCsys" in selected else None
    created = group[1]
    plan = []
    for name in names:
        if name not in bcs or name not in states or bc_copy_group(bcs[name], states[name]) != group:
            raise ValueError("%s is incompatible with %s in %s." % (name, sourceName, stepName))
        bc = bcs[name]
        if properties is None and not created and _bc_definition(bc) != _bc_definition(source):
            raise ValueError("%s has different creation settings. Copy the creation step first." % name)
        with _editable_bc(bc):
            old = _bc_values(bc, states[name], group, selected)
            links = {}
            if region is not None and bc.region != source.region:
                links["region"] = region
            if "localCsys" in selected and (frame is not None or bc.localCsys is not None):
                # Equal integer IDs may refer to different instances.
                links["localCsys"] = frame
            edits = {key: value for key, value in wanted.items() if value != old[key]}
            if not created:
                edits = {key: abaqusConstants.FREED if value == UNSET else value
                         for key, value in edits.items()}
            if edits or links:
                plan.append((name, links, edits))

    backups = {}
    try:
        for name, links, edits in plan:
            bc = bcs[name]
            suppressed = bc.suppressed
            with _editable_bc(bc):
                # Native copies retain the full step history, including later explicit edits.
                backup = "CMTBackup_" + uuid4().hex
                model.BoundaryCondition(name=backup, objectToCopy=bc)
                backups[name] = (backup, suppressed)
                if created:
                    bc.setValues(**links, **edits)
                else:
                    if links:
                        bc.setValues(**links)
                    if edits:
                        bc.setValuesInStep(stepName=stepName, **edits)
    except Exception as error:
        failed = name
        recovery = []
        for name, (backup, suppressed) in reversed(tuple(backups.items())):
            try:
                if suppressed:
                    bcs[backup].suppress()
                del bcs[name]
                bcs.changeKey(fromName=backup, toName=name)
            except Exception as rollback_error:
                recovery.append("%s (backup %s): %s" % (name, backup, rollback_error))
        detail = " Check " + ", ".join(recovery) if recovery else ""
        raise ValueError("Could not copy to %s in %s: %s.%s" % (failed, stepName, error, detail))
    for backup, suppressed in backups.values():
        del bcs[backup]
    print("Copied %s in %s to %d BC(s); %d already matched." %
          (sourceName, stepName, len(plan), len(names) - len(plan)))


def friction_properties(modelName):
    model = mdb.models[modelName]
    created, skipped = [], []
    try:
        for name, mu in (("F03", 0.3), ("F07", 0.7), ("F09", 0.9)):
            if name in model.interactionProperties:
                skipped.append(name)
                continue
            prop = model.ContactProperty(name)
            created.append(name)
            prop.NormalBehavior(pressureOverclosure=HARD, allowSeparation=ON,
                                constraintEnforcementMethod=DEFAULT)
            prop.TangentialBehavior(formulation=PENALTY, directionality=ISOTROPIC,
                                    table=((mu,),), maximumElasticSlip=FRACTION, fraction=0.005)
    except Exception:
        for name in created:
            del model.interactionProperties[name]
        raise
    print("Contact properties created: %s. Existing names skipped: %s." %
          (", ".join(created) or "none", ", ".join(skipped) or "none"))


def library_sections(modelName, selection):
    from material import createMaterialFromDataString
    import i18n
    model = mdb.models[modelName]
    entries = json.loads(zlib.decompress(base64.b64decode(selection)).decode("utf-8"))
    names = [name for name, version, data in entries]
    if not names or len(set(names)) != len(names):
        raise ValueError("Select at least one material and only one entry per material name.")
    for name in names:
        if name in model.sections:
            section = model.sections[name]
            if type(section).__name__ != "HomogeneousSolidSection" or section.material != name:
                raise ValueError("Section '%s' already exists with a different type or material." % name)

    new_materials, new_sections = [], []
    try:
        for name, version, data in entries:
            if name not in model.materials:
                new_materials.append(name)
                # CAE's library converter prints its status even for some errors.
                output = StringIO()
                with redirect_stdout(output):
                    createMaterialFromDataString(modelName, name, version, data)
                success = i18n.tr("Material '%s' has been copied to the current model." % name)
                if success not in output.getvalue().splitlines():
                    raise ValueError("CAE could not import '%s'. %s" % (name, output.getvalue().strip()))
            if name not in model.sections:
                model.HomogeneousSolidSection(name=name, material=name)
                new_sections.append(name)
    except Exception:
        for name in new_sections:
            del model.sections[name]
        for name in new_materials:
            if name in model.materials:
                del model.materials[name]
        raise
    print("Imported %d materials and created %d homogeneous solid sections. "
          "Used existing model definitions for matching names." % (len(new_materials), len(new_sections)))


def _positive(value, label):
    if not math.isfinite(value) or value <= 0:
        raise ValueError("%s must be a positive, finite number." % label)


def _make_steps(model, count, target=None):
    if count < 1:
        raise ValueError("Enter at least one step.")
    names = ["Step-%d" % n for n in range(1, count + 1)]
    conflicts = [name for name in names if name in model.steps]
    for name, repo in (("F-Output-1", model.fieldOutputRequests),
                       ("H-Output-1", model.historyOutputRequests)):
        if name in repo:
            conflicts.append(name)
    if conflicts:
        raise ValueError("These names are already in use: " + ", ".join(conflicts))

    previous = "Initial"
    created = []
    try:
        for name in names:
            if target is None:
                model.ImplicitDynamicsStep(name=name, previous=previous, maxNumInc=100000,
                                           initialInc=0.0001, minInc=1e-13, amplitude=RAMP,
                                           matrixStorage=UNSYMMETRIC, nlgeom=ON)
            else:
                scaling = (SEMI_AUTOMATIC, MODEL, AT_BEGINNING, 0.0, target,
                           BELOW_MIN, 0, 0, 0.0, 0.0, 0, None)
                model.ExplicitDynamicsStep(name=name, previous=previous,
                                           massScaling=(scaling,), improvedDtMethod=ON)
            created.append(name)
            previous = name
        model.FieldOutputRequest(name="F-Output-1", createStepName=names[0],
                                 variables=PRESELECT, timeInterval=0.02)
        model.HistoryOutputRequest(name="H-Output-1", createStepName=names[0],
                                   variables=PRESELECT, timeInterval=0.02)
    except Exception:
        for name in reversed(created):
            del model.steps[name]
        raise
    print("Created %s in %s." % (", ".join(names), model.name))


def implicit_steps(modelName, count):
    _make_steps(mdb.models[modelName], count)


def explicit_steps(modelName, count, target):
    _positive(target, "Target stable time increment")
    _make_steps(mdb.models[modelName], count, target)


def rename_rp(modelName=None):
    part = session.viewports[session.currentViewportName].displayedObject
    part_model = getattr(part, "modelName", None)
    if (part_model not in mdb.models.keys() or (modelName is not None and modelName != part_model)
            or getattr(part, "name", None) not in mdb.models[part_model].parts):
        raise ValueError("Display the part containing the reference point.")
    name = "RP_" + part.name
    rp_ids = set(part.referencePoints.keys())
    candidates = [key for key in part.features.keys() if part.features[key].id in rp_ids]
    if name in candidates:
        return
    old = "RP" if "RP" in candidates else (candidates[0] if len(candidates) == 1 else None)
    if old is None or name in part.features:
        raise ValueError("Expected one part reference point or a reference point named RP, "
                         "with the destination name available.")
    part.features.changeKey(fromName=old, toName=name)
    print("Renamed %s to %s." % (old, name))


def create_job(modelName):
    if modelName in mdb.jobs:
        raise ValueError("A job named %s already exists." % modelName)
    mdb.Job(name=modelName, model=modelName, type=ANALYSIS, memory=90,
            memoryUnits=PERCENTAGE, getMemoryFromAnalysis=True,
            explicitPrecision=SINGLE, nodalOutputPrecision=SINGLE,
            echoPrint=OFF, modelPrint=OFF, contactPrint=OFF, historyPrint=OFF,
            resultsFormat=ODB, numThreadsPerMpiProcess=1, multiprocessingMode=DEFAULT,
            numCpus=1, numGPUs=0)
    print("Created job %s." % modelName)


def mesh_all(modelName, surfaceSize, solidSize, remesh=False):
    _positive(surfaceSize, "Surface size")
    _positive(solidSize, "Solid size")
    model = mdb.models[modelName]
    issues = []
    for name in sorted(model.parts.keys()):
        part = model.parts[name]
        try:
            if not len(part.edges):
                print("%s: skipped (no meshable geometry)." % name)
                continue
            if len(part.elements):
                if not remesh:
                    if part.getUnmeshedRegions() is not None:
                        issues.append("%s: existing mesh is partial; enable replacement to remesh" % name)
                    else:
                        print("%s: skipped (already meshed)." % name)
                    continue
                native_labels = set()
                for geometry in (part.cells, part.faces, part.edges):
                    for entity in geometry:
                        native_labels.update(element.label for element in entity.getElements())
                    if len(native_labels) == len(part.elements):
                        break
                if len(native_labels) != len(part.elements):
                    print("%s: skipped (contains orphan elements)." % name)
                    continue
                part.deleteMesh()
            size = solidSize if len(part.cells) else surfaceSize
            part.seedPart(size=size, deviationFactor=0.1, minSizeFactor=0.1)
            part.generateMesh()
            if not len(part.elements) or part.getUnmeshedRegions() is not None:
                raise ValueError("incomplete mesh; inspect the part's mesh controls")
            print("%s: %d elements, seed %g." % (name, len(part.elements), size))
        except Exception as error:
            issues.append("%s: %s" % (name, error))
    if issues:
        raise ValueError("Meshing finished with the following issues. Successful parts retain "
                         "their meshes.\n" + "\n".join(issues))


def clip_bcs(modelName, source, target, stepName, amplitude):
    model = mdb.models[modelName]
    sets = model.rootAssembly.sets
    groups = numbered_sets(sets.keys())
    if source == target or source not in groups or target not in groups:
        raise ValueError("Choose two different numbered assembly set families.")
    sources, targets = groups[source], groups[target]
    if sources.keys() != targets.keys():
        raise ValueError("Unmatched numbered sets: " + ", ".join(
            name for i in sorted(sources.keys() ^ targets.keys())
            for name in (sources.get(i) or targets[i])))
    if stepName not in model.steps or type(model.steps[stepName]).__name__ not in MOTION_STEPS:
        raise ValueError("Choose a general static, implicit dynamics or explicit dynamics step.")
    if amplitude != AUTO_RAMP and amplitude not in model.amplitudes:
        raise ValueError("Select an existing amplitude or create a smooth ramp.")

    moves = []
    for i in sorted(sources):
        if len(sources[i]) != 1 or len(targets[i]) != 1:
            raise ValueError("Multiple set names use index %d in one family." % i)
        src, dst = sources[i][0], targets[i][0]
        name = src + "_moveBC"
        if name in model.boundaryConditions:
            raise ValueError("Boundary condition already exists: " + name)
        if not len(sets[src].nodes) or not len(sets[dst].nodes):
            raise ValueError("Both sets must contain mesh nodes: %s, %s." % (src, dst))
        start = sets[src].nodes[0].coordinates
        end = sets[dst].nodes[0].coordinates
        moves.append((name, src, dst, tuple(b-a for a, b in zip(start, end))))

    created = []
    new_amp = None
    try:
        if amplitude == AUTO_RAMP:
            amplitude = "ClipRamp"
            n = 1
            while amplitude in model.amplitudes:
                n += 1
                amplitude = "ClipRamp-%d" % n
            model.SmoothStepAmplitude(name=amplitude, timeSpan=STEP,
                                      data=((0.0, 0.0), (model.steps[stepName].timePeriod, 1.0)))
            new_amp = amplitude
        for name, src, dst, vector in moves:
            bc = model.DisplacementBC(name=name, createStepName="Initial",
                                      region=sets[src], u1=SET, u2=SET, u3=SET)
            created.append(name)
            bc.setValuesInStep(stepName=stepName, u1=vector[0], u2=vector[1], u3=vector[2],
                               amplitude=amplitude)
    except Exception:
        for name in reversed(created):
            del model.boundaryConditions[name]
        if new_amp is not None:
            del model.amplitudes[new_amp]
        raise
    for name, src, dst, vector in moves:
        print("%s: %s to %s, global displacement %s" % (name, src, dst, vector))
