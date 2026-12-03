"""Model and result selections shared by the GUI and kernel."""
import re

KEEP_CURRENT = "Keep current"
PART_TYPES = {"Deformable": "DEFORMABLE_BODY", "Discrete rigid": "DISCRETE_RIGID_SURFACE",
              "Eulerian": "EULERIAN"}
PART_SPACES = {"3D": "THREE_D", "2D planar": "TWO_D_PLANAR", "Axisymmetric": "AXISYMMETRIC"}

AUTO_RAMP = "<Create smooth ramp>"
NO_SET = "<Leave region unassigned>"
NO_CSYS = "<No CSYS link>"
MOTION_STEPS = ("StaticStep", "ImplicitDynamicsStep", "ExplicitDynamicsStep")
RESULT_COMPONENTS = tuple(family + str(axis) for family in ("U", "UR", "RF", "RM")
                          for axis in (1, 2, 3))
GLOBAL_FRAME = "Global"
PER_SET = "One curve per set"
COMBINED = "Combine selected nodes"


BC_COMPONENTS = {
    "DisplacementBC": ("u1", "u2", "u3", "ur1", "ur2", "ur3"),
    "VelocityBC": ("v1", "v2", "v3", "vr1", "vr2", "vr3"),
    "AccelerationBC": ("a1", "a2", "a3", "ar1", "ar2", "ar3"),
    "TemperatureBC": ("magnitude",),
    "PorePressureBC": ("magnitude",),
    "ElectricPotentialBC": ("magnitude",),
}


def bc_copy_group(bc, state):
    kind = type(bc).__name__.removesuffix("Proxy")
    status = str(state.status)
    if kind in BC_COMPONENTS and status in ("CREATED", "MODIFIED", "PROPAGATED"):
        return kind, status == "CREATED"
    return None


def bc_copy_fields(bc, state, group):
    kind, created = group
    fields = ["region"]
    if kind in ("DisplacementBC", "VelocityBC", "AccelerationBC"):
        fields.append("localCsys")
    fields.extend(BC_COMPONENTS[kind])
    fields.append("amplitude")
    if kind == "TemperatureBC":
        fields.append("dof")
    if str(getattr(state, "buckleCase", "NOT_APPLICABLE")) != "NOT_APPLICABLE":
        fields.append("buckleCase")
    if created and hasattr(bc, "distributionType"):
        fields.append("distribution")
    if created and hasattr(bc, "fixed"):
        fields.append("fixed")
    return fields


def bc_csys_candidates(model, datum_id):
    """CAE 2026 exposes the datum feature ID without its assembly or instance owner."""
    assembly = model.rootAssembly
    choices = {}

    def match(owner, features, prefix):
        if datum_id in owner.datums.keys():
            datum = owner.datums[datum_id]
            if type(datum).__name__.removesuffix("Proxy") == "DatumCsys":
                choices[prefix + features[datum_id].name] = datum

    match(assembly, assembly.featuresById, "Assembly / ")
    for name, instance in assembly.instances.items():
        part_name = getattr(instance, "partName", None)
        if part_name and part_name in model.parts:
            match(instance, model.parts[part_name].featuresById, "Instance / " + name + " / ")
    return choices


def natural_key(name):
    return tuple(int(s) if i % 2 else s.casefold()
                 for i, s in enumerate(re.split(r"([0-9]+)", name)))


def result_frames(session, odb_name):
    """Read ODB and session-created datums without modifying the database."""
    def cartesian(assembly, scope):
        return {scope + " / " + name: datum for name, datum in assembly.datumCsyses.items()
                if str(datum.coordSysType) == "CARTESIAN"}

    frames = cartesian(session.odbs[odb_name].rootAssembly, "ODB")
    if odb_name in session.scratchOdbs:
        frames.update(cartesian(session.scratchOdbs[odb_name].rootAssembly, "Session"))
    return frames


def numbered_sets(names):
    groups = {}
    for name in names:
        match = re.fullmatch(r"(.+)_(\d+)", name)
        if match:
            group, number = match.groups()
            groups.setdefault(group, {}).setdefault(int(number), []).append(name)
    return groups


def _station(name):
    match = re.fullmatch(r"(.+)_(\d+)", name)
    return (match[1] + "_{n}", int(match[2])) if match else None


def bc_link_choices(model):
    """Build display choices and their exact targets in both GUI and kernel."""
    assembly = model.rootAssembly
    sets, systems = {}, {}

    def add_series(options, scope, station, target):
        if station:
            pattern, index = station
            slots = options.setdefault("Numbered / " + scope + pattern, {})
            slots.setdefault(index, []).append(target)

    for name in assembly.sets.keys():
        sets["Shared / " + name] = {None: [name]}
        add_series(sets, "", _station(name), name)

    def add_systems(owner, instance_name, datums, part_name=None):
        scope = "Instance / " if instance_name else "Assembly / "
        part_station = _station(part_name) if part_name else None
        for key in datums.keys():
            if type(datums[key]).__name__.removesuffix("Proxy") != "DatumCsys":
                continue
            name = owner.featuresById[key].name
            target = (instance_name, key)
            systems["Shared / " + scope + (instance_name + " / " if instance_name else "") + name] = {None: [target]}
            station = _station(name)
            if part_station:
                # Additional imported frames append _2, _3, ... AFTER the station number.
                extra = re.fullmatch(re.escape("CSYS_" + part_name) + r"(_\d+)?", name)
                if extra:
                    pattern, index = part_station
                    station = ("CSYS_" + pattern + (extra[1] or ""), index)
            add_series(systems, scope, station, target)

    add_systems(assembly, "", assembly.datums)
    for instance_name in assembly.instances.keys():
        inst = assembly.instances[instance_name]
        part_name = getattr(inst, "partName", None)
        if part_name and part_name in model.parts:
            add_systems(model.parts[part_name], instance_name, inst.datums, part_name)
    return sets, systems
