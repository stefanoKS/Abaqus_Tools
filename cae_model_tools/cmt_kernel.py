"""Abaqus/CAE kernel commands for the model preparation toolbox."""
import math

from abaqus import mdb, session
from abaqusConstants import (ANALYSIS, AT_BEGINNING, BELOW_MIN, DEFAULT, MODEL, ODB,
                             OFF, ON, PERCENTAGE, PRESELECT, RAMP, SEMI_AUTOMATIC, SET,
                             SINGLE, STEP, UNSYMMETRIC)
import assembly
import job
import load
import mesh
import step

from cmt_names import AUTO_RAMP, MOTION_STEPS, numbered_sets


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


def rename_rp(modelName):
    part = session.viewports[session.currentViewportName].displayedObject
    model = mdb.models[modelName]
    if getattr(part, "modelName", None) != modelName or getattr(part, "name", None) not in model.parts:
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
