"""Kernel command for the STEP part importer."""

import os
import re

from abaqus import mdb, session
from abaqusConstants import CARTESIAN, DEFORMABLE_BODY, THREE_D
import part

from nx_step_frames import read_frames


def _import_part(fileName, model):
    frames = read_frames(fileName)
    stem = os.path.splitext(os.path.basename(fileName))[0]
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_-") or "Part"
    if not stem[0].isalpha():
        stem = "Part_" + stem
    name = stem[:64].rstrip("_-")
    index = 2
    while name in model.parts:
        name = "%s_%d" % (stem[:60].rstrip("_-"), index)
        index += 1
    geometry = mdb.openStep(fileName, scale=1.0)
    try:
        imported = model.PartFromGeometryFile(name=name, geometryFile=geometry, combine=True,
                                              dimensionality=THREE_D, type=DEFORMABLE_BODY)
        if not imported.geometryValidity:
            raise ValueError("Abaqus marked the STEP geometry invalid. For a solid NX part, "
                             "export Solids and Coordinate Systems with Curves off. Loose "
                             "construction points can prevent CAE from adding part features.")
        for i, (origin, x, y) in enumerate(frames, 1):
            feature_name = "CSYS_" + name
            if i > 1:
                feature_name += "_%d" % i
            imported.DatumCsysByThreePoints(
                name=feature_name, coordSysType=CARTESIAN, origin=origin,
                point1=tuple(a+b for a, b in zip(origin, x)),
                point2=tuple(a+b for a, b in zip(origin, y)))
    except Exception:
        if name in model.parts:
            del model.parts[name]
        raise
    return name


def _display(part_object):
    if session.attachedToGui:
        vp = session.viewports[session.currentViewportName]
        vp.setValues(displayedObject=part_object)
        vp.view.fitView()


def import_step(fileName, modelName):
    model = mdb.models[modelName]
    name = _import_part(fileName, model)
    _display(model.parts[name])
    return name


def import_steps(fileNames, modelName):
    if not fileNames:
        raise ValueError("Select at least one STEP file.")
    model = mdb.models[modelName]
    imported, failures = [], []
    for path in fileNames:
        try:
            name = _import_part(path, model)
        except Exception as error:
            failures.append("%s: %s" % (path, error))
            continue
        imported.append(name)
        print("Imported %s as %s." % (path, name))
    if imported:
        _display(model.parts[imported[-1]])
    summary = "Imported %d of %d STEP files." % (len(imported), len(fileNames))
    if failures:
        report = summary + "\n" + "\n".join(failures)
        print(report)
        raise ValueError(report)
    print(summary)
    return imported
