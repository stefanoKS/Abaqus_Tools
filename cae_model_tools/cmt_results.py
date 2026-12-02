"""Abaqus Visualization kernel commands for nodal field-output curves."""
import math
import os
from itertools import zip_longest

from abaqus import session
from abaqusConstants import DOUBLE_PRECISION, NODAL, TIME
import visualization
import xyPlot

from cmt_names import COMBINED, GLOBAL_FRAME, PER_SET, RESULT_COMPONENTS, result_frames
from cmt_xlsx import grid_rows, write_workbook


def _component_label(component, invert):
    return ("-" if invert else "") + component + (" [deg]" if component.startswith("UR") else "")


def _axis(component, frame, invert=False):
    return "%s (%s, %s)" % (_component_label(component, invert), frame,
                            "total" if component[:-1] in ("RF", "RM") else "mean")


def _field_indices(frame, component, direction):
    family = component[:-1]
    labels = [family + str(i) for i in (1, 2, 3)] if direction else [component]
    candidates = {"UR": ("UR", "U"), "RM": ("RM", "RF")}.get(family, (family,))
    for name in candidates:
        if name in frame.fieldOutputs:
            field = frame.fieldOutputs[name]
            if all(label in field.componentLabels for label in labels):
                return field, [field.componentLabels.index(label) for label in labels]


def _region(assembly, nodeSet):
    scope, name = nodeSet.split(" / ", 1)
    if scope == "Assembly":
        region = assembly.nodeSets[name]
        members = {(key, n.label) for key, nodes in zip(region.instanceNames, region.nodes)
                   for n in nodes}
        if len(members) != sum(len(nodes) for nodes in region.nodes):
            raise ValueError("The ODB reports ambiguous instance membership for this set. "
                             "Select an instance node set or recreate the assembly set.")
    else:
        instance, name = name.split(" / ", 1)
        region = assembly.instances[instance].nodeSets[name]
        members = {(instance, n.label) for n in region.nodes}
    if not members:
        raise ValueError("The selected node set is empty: " + nodeSet)
    return region, members


def _direction(component, frame, datums):
    if component not in RESULT_COMPONENTS:
        raise ValueError("Choose a U, UR, RF or RM component.")
    if frame == GLOBAL_FRAME:
        return None
    if frame not in datums:
        raise ValueError("Reopen the tool and select an available Cartesian CSYS: " + frame)
    vector = getattr(datums[frame], {"1": "xAxis", "2": "yAxis", "3": "zAxis"}[component[-1]])
    norm = math.hypot(*vector)
    if len(vector) != 3 or not math.isfinite(norm) or norm == 0:
        raise ValueError("Choose a Cartesian datum with defined reference axes: " + frame)
    return tuple(float(a)/norm for a in vector)


def _nodal(field_indices, region, members, direction, component, selection, time):
    field, indices = field_indices
    subset = field.getSubset(region=region, position=NODAL, readOnly=True)
    nodal = {}
    for value in subset.values:
        key = (value.instance.name, value.nodeLabel)
        if key in members:
            vector = value.dataDouble if value.precision == DOUBLE_PRECISION else value.data
            nodal[key] = (math.fsum(float(vector[i])*a for i, a in zip(indices, direction))
                          if direction else float(vector[indices[0]]))
    if len(nodal) != len(members):
        raise ValueError("%s covers %d of %d nodes in %s at step time %g." %
                         (component, len(nodal), len(members), selection, time))
    return nodal


def _aggregate(nodal, component, invert):
    total = math.fsum(nodal.values())
    if invert:
        total = -total
    if component[:-1] in ("RF", "RM"):
        return total
    mean = total / len(nodal)
    return math.degrees(mean) if component.startswith("UR") else mean


def _curves(odbName, stepName, nodeSet, xComponent, yComponent, xFrame, yFrame, mode,
            invertX=False, invertY=False):
    if odbName not in session.odbs:
        raise ValueError("Reopen the selected ODB.")
    odb = session.odbs[odbName]
    step = odb.steps[stepName]
    if step.domain != TIME:
        raise ValueError("Choose a time-domain analysis step.")
    names = [nodeSet] if isinstance(nodeSet, str) else list(dict.fromkeys(nodeSet))
    if not names or mode not in (PER_SET, COMBINED):
        raise ValueError("Choose at least one node set and a curve mode.")
    regions = [(name, *_region(odb.rootAssembly, name)) for name in names]
    datums = result_frames(session, odbName) if (xFrame, yFrame) != (GLOBAL_FRAME, GLOBAL_FRAME) else {}
    axes = [(c, _direction(c, frame, datums)) for c, frame in
            ((xComponent, xFrame), (yComponent, yFrame))]
    combined = mode == COMBINED and len(names) > 1
    combined_label = "Combined (%d sets)" % len(names)
    curves = {name: [] for name in ([combined_label] if combined else names)}
    for fr in step.frames:
        fields = [_field_indices(fr, c, direction) for c, direction in axes]
        if any(field is None for field in fields):
            continue
        union = [{}, {}]
        for name, region, members in regions:
            values = [_nodal(field, region, members, direction, c, name, fr.frameValue)
                      for field, (c, direction) in zip(fields, axes)]
            if combined:
                for dest, data in zip(union, values):
                    dest.update(data)
            else:
                curves[name].append((fr.frameValue, _aggregate(values[0], xComponent, invertX),
                                     _aggregate(values[1], yComponent, invertY)))
        if combined:
            curves[combined_label].append((fr.frameValue, _aggregate(union[0], xComponent, invertX),
                                           _aggregate(union[1], yComponent, invertY)))
    for name, points in curves.items():
        if not points:
            raise ValueError("No paired field frames for %s and %s. Projection requires all three "
                             "global components of each projected vector." % (xComponent, yComponent))
        if not all(math.isfinite(v) for point in points for v in point):
            raise ValueError("Nonfinite field output for " + name)
    return curves


def plot_ur(odbName, stepName, nodeSet, xComponent, yComponent, xFrame=GLOBAL_FRAME,
            yFrame=GLOBAL_FRAME, mode=PER_SET, invertX=False, invertY=False):
    curves = _curves(odbName, stepName, nodeSet, xComponent, yComponent, xFrame, yFrame, mode,
                     invertX, invertY)
    i = 1
    prefix = "%s vs %s " % (yComponent, xComponent)
    while True:
        name = prefix + str(i)
        data_names = [name] if len(curves) == 1 else [name + " - %d" % j for j in range(1, len(curves)+1)]
        if name not in session.xyPlots and all(n not in session.xyDataObjects for n in data_names):
            break
        i += 1
    x_label, y_label = _axis(xComponent, xFrame, invertX), _axis(yComponent, yFrame, invertY)
    traces = []
    for data_name, (selection, points) in zip(data_names, curves.items()):
        sources = ", ".join(nodeSet) if mode == COMBINED and not isinstance(nodeSet, str) else selection
        description = "%s vs %s | %s | %s | %s" % (y_label, x_label, sources, stepName, os.path.basename(odbName))
        data = session.XYData(name=data_name, data=tuple((x, y) for _, x, y in points),
                              sourceDescription=description, legendLabel=selection,
                              xValuesLabel=x_label, yValuesLabel=y_label)
        traces.append(session.Curve(xyData=data))
    plot = session.XYPlot(name=name)
    chart = list(plot.charts.values())[0]
    chart.setValues(curvesToPlot=tuple(traces))
    chart.axes1[0].axisData.setValues(useSystemTitle=False, title=x_label)
    chart.axes2[0].axisData.setValues(useSystemTitle=False, title=y_label)
    session.viewports[session.currentViewportName].setValues(displayedObject=plot)
    return name


def export_ur(odbName, stepName, nodeSet, xComponent, yComponent, interval, filename,
              xFrame=GLOBAL_FRAME, yFrame=GLOBAL_FRAME, mode=PER_SET,
              invertX=False, invertY=False, transpose=False, groupSets=True):
    if not math.isfinite(interval) or interval <= 0:
        raise ValueError("X interval must be positive and finite.")
    curves = _curves(odbName, stepName, nodeSet, xComponent, yComponent, xFrame, yFrame, mode,
                     invertX, invertY)
    header = (_axis(xComponent, xFrame, invertX), _axis(yComponent, yFrame, invertY), "Step time", "Node set")
    names = [nodeSet] if isinstance(nodeSet, str) else list(dict.fromkeys(nodeSet))
    meta = [("ODB", odbName), ("Step", stepName), ("Mode", mode), ("X", header[0]),
            ("Y", header[1]), ("X interval (deg)" if xComponent.startswith("UR") else "X interval (model units)", interval)]
    meta.extend(("Node set", s) for s in names)

    def samples(selection):
        points = curves[selection]
        count = 0
        for sample in grid_rows(points, interval):
            count += 1
            yield sample
        meta.extend([("Curve", selection), ("Paired field frames", len(points)), ("Samples", count)])

    def source_label(selection):
        source = ", ".join(names) if mode == COMBINED else selection
        return source if len(source) <= 32750 else selection + " (see Selection sheet)"

    def stacked_rows():
        for selection in curves:
            source = source_label(selection)
            for sample in samples(selection):
                yield sample + (source,)

    def paired_rows():
        # Keep each curve in acquisition order, including holds and repeated crossings.
        for row in zip_longest(*(samples(s) for s in curves), fillvalue=(None, None)):
            yield tuple(value for sample in row for value in sample[:2])

    if groupSets:
        fields = (_component_label(xComponent, invertX), _component_label(yComponent, invertY))
        header = tuple("%s | %s" % (field, source_label(s)) for s in curves for field in fields)
        rows = paired_rows()
    else:
        rows = stacked_rows()
    path, count = write_workbook(filename, header, rows, meta, transpose=transpose)
    print("Exported %d sample rows (%d curves) to %s" % (count, len(curves), path))
