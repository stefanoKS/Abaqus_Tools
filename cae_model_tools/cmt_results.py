"""Abaqus Visualization kernel commands for nodal field-output curves."""
import math
import os

from abaqus import session
from abaqusConstants import DOUBLE_PRECISION, NODAL, TIME
import visualization
import xyPlot

from cmt_names import RESULT_COMPONENTS
from cmt_xlsx import grid_rows, write_workbook


def _axis(component):
    return component + (" (set total)" if component[:-1] in ("RF", "RM") else " (set mean)")


def _field_for_component(frame, component):
    family = component[:-1]
    candidates = {"UR": ("UR", "U"), "RM": ("RM", "RF")}.get(family, (family,))
    for name in candidates:
        if name in frame.fieldOutputs:
            field = frame.fieldOutputs[name]
            if component in field.componentLabels:
                return field


def _extract(odbName, stepName, nodeSet, xComponent, yComponent):
    if odbName not in session.odbs:
        raise ValueError("Reopen the selected ODB.")
    odb = session.odbs[odbName]
    step = odb.steps[stepName]
    if step.domain != TIME:
        raise ValueError("Choose a time-domain analysis step.")
    assembly = odb.rootAssembly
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
    node_count = len(members)
    if not node_count:
        raise ValueError("The selected node set is empty.")
    components = (xComponent, yComponent)
    if any(c not in RESULT_COMPONENTS for c in components):
        raise ValueError("Choose a U, UR, RF or RM component for each axis.")
    points = []
    for fr in step.frames:
        fields = {c: _field_for_component(fr, c) for c in components}
        if any(field is None for field in fields.values()):
            continue
        values = {}
        for c, field in fields.items():
            index = field.componentLabels.index(c)
            subset = field.getSubset(region=region, position=NODAL, readOnly=True)
            # Shared part instances can reuse node labels. Match both identifiers.
            nodal = {}
            for value in subset.values:
                key = (value.instance.name, value.nodeLabel)
                if key in members:
                    vector = value.dataDouble if value.precision == DOUBLE_PRECISION else value.data
                    nodal[key] = vector[index]
            if len(nodal) != node_count:
                raise ValueError("%s covers %d of %d selected nodes at step time %g. "
                                 "Choose a set with complete field output." %
                                 (c, len(nodal), node_count, fr.frameValue))
            total = math.fsum(nodal.values())
            values[c] = total if c[:-1] in ("RF", "RM") else total/node_count
        point = (fr.frameValue, values[xComponent], values[yComponent])
        if not all(map(math.isfinite, point)):
            raise ValueError("Nonfinite field output at step time %g." % fr.frameValue)
        points.append(point)
    if not points:
        raise ValueError("No frames contain both %s and %s. Check the nodal field output "
                         "requests and saved frame times. UR and RM require nodes with "
                         "rotational degrees of freedom." % components)
    return points


def plot_ur(odbName, stepName, nodeSet, xComponent, yComponent):
    points = _extract(odbName, stepName, nodeSet, xComponent, yComponent)
    i = 1
    prefix = "%s vs %s " % (yComponent, xComponent)
    while prefix + str(i) in session.xyPlots or prefix + str(i) in session.xyDataObjects:
        i += 1
    name = prefix + str(i)
    legend = "%s vs %s | %s | %s | %s" % (yComponent, xComponent, nodeSet, stepName,
                                            os.path.basename(odbName))
    data = session.XYData(name=name, data=tuple((x,y) for _,x,y in points),
                          sourceDescription=legend, legendLabel=legend,
                          xValuesLabel=_axis(xComponent), yValuesLabel=_axis(yComponent))
    plot = session.XYPlot(name=name)
    chart = list(plot.charts.values())[0]
    chart.setValues(curvesToPlot=(session.Curve(xyData=data),))
    chart.axes1[0].axisData.setValues(useSystemTitle=False, title=_axis(xComponent))
    chart.axes2[0].axisData.setValues(useSystemTitle=False, title=_axis(yComponent))
    session.viewports[session.currentViewportName].setValues(displayedObject=plot)
    return name


def export_ur(odbName, stepName, nodeSet, xComponent, yComponent, interval, filename):
    if not math.isfinite(interval) or interval <= 0:
        raise ValueError("X interval must be positive and finite.")
    points = _extract(odbName, stepName, nodeSet, xComponent, yComponent)
    header = (_axis(xComponent), _axis(yComponent), "Step time")
    meta = (("ODB", odbName), ("Step", stepName), ("Node set", nodeSet),
            ("X", header[0]), ("Y", header[1]), ("X interval (model units)", interval),
            ("Paired field frames", len(points)))
    path, count = write_workbook(filename, header, grid_rows(points, interval), meta)
    print("Exported %d sampled rows to %s" % (count, path))
