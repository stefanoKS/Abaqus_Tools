"""Numbered assembly set names shared by the GUI and kernel."""
import re

AUTO_RAMP = "<Create smooth ramp>"
MOTION_STEPS = ("StaticStep", "ImplicitDynamicsStep", "ExplicitDynamicsStep")


def numbered_sets(names):
    groups = {}
    for name in names:
        match = re.fullmatch(r"(.+)_(\d+)", name)
        if match:
            group, number = match.groups()
            groups.setdefault(group, {}).setdefault(int(number), []).append(name)
    return groups
