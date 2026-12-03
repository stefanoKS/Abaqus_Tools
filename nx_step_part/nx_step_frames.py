"""Read NX supplemental coordinate systems in a flat Part 21 STEP export."""

import math
import re


# Mask STEP strings and comments before interpreting delimiters or entity IDs.
_LITERALS = re.compile(r"'(?:[^']|'')*'|/\*.*?\*/", re.S)
_ENTITY = re.compile(r"#(\d+)\s*=\s*([^;]+);")
_REP = re.compile(r"CONSTRUCTIVE_GEOMETRY_REPRESENTATION\s*\(\s*''\s*,\s*"
                  r"\(([^()]*)\)\s*,\s*#(\d+)\s*\)")
_PLACEMENT = re.compile(r"AXIS2_PLACEMENT_3D\s*\(\s*''\s*,\s*#(\d+)\s*,\s*"
                        r"(#\d+|\$)\s*,\s*(#\d+|\$)\s*\)")


def _triple(entities, ref, kind):
    m = re.fullmatch(kind + r"\s*\(\s*''\s*,\s*\(([^()]*)\)\s*\)", entities[ref])
    if not m:
        raise ValueError("Invalid STEP %s at #%s." % (kind, ref))
    values = tuple(float(s) for s in m[1].split(","))
    if len(values) != 3 or not all(map(math.isfinite, values)):
        raise ValueError("Expected three finite coordinates at #%s." % ref)
    return values


def _unit(vector):
    length = math.hypot(*vector)
    if length < 1.e-12:
        raise ValueError("The STEP datum contains a zero or degenerate direction.")
    return tuple(v / length for v in vector)


def _cross(a, b):
    return (a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2], a[0]*b[1] - a[1]*b[0])


def read_frames(path):
    with open(path, encoding="latin-1") as stream:
        data = _LITERALS.sub(lambda m: "''" if m[0][0] == "'" else " ", stream.read()).upper()
    entities = {m[1]: m[2].strip() for m in _ENTITY.finditer(data)}
    frames = {}
    for record in entities.values():
        if re.search(r"\b(NEXT_ASSEMBLY_USAGE_OCCURRENCE|MAPPED_ITEM|"
                     r"REPRESENTATION_RELATIONSHIP_WITH_TRANSFORMATION)\s*\(", record):
            raise ValueError("Export the NX part in its own coordinates. This STEP uses component placements.")
        rep = _REP.fullmatch(record)
        if not rep:
            continue
        placements = [ref for ref in re.findall(r"#(\d+)", rep[1])
                      if entities[ref].startswith("AXIS2_PLACEMENT_3D")]
        if not placements:
            continue
        context = entities[rep[2]]
        units = re.search(r"GLOBAL_UNIT_ASSIGNED_CONTEXT\s*\(\s*\(([^()]*)\)", context)
        length_units = [] if not units else [
            entities[i] for i in re.findall(r"#(\d+)", units[1]) if "LENGTH_UNIT" in entities[i]]
        if len(length_units) != 1 or not re.search(
                r"SI_UNIT\s*\(\s*\.MILLI\.\s*,\s*\.METRE\.\s*\)", length_units[0]):
            raise ValueError("Export the NX STEP in millimetres so geometry and datums use the same scale.")
        for ref in placements:
            record = entities[ref]
            axis = _PLACEMENT.fullmatch(record)
            if not axis:
                raise ValueError("Unsupported supplemental placement at #%s." % ref)
            origin = _triple(entities, axis[1], "CARTESIAN_POINT")
            z = (0, 0, 1) if axis[2] == "$" else _unit(_triple(entities, axis[2][1:], "DIRECTION"))
            if axis[3] == "$":
                x_hint = (0, 1, 0) if abs(z[0]) > 0.999999999999 else (1, 0, 0)
            else:
                x_hint = _unit(_triple(entities, axis[3][1:], "DIRECTION"))
            y = _unit(_cross(z, x_hint))
            x = _cross(y, z)
            frames[ref] = (origin, x, y)
    return list(frames.values())
