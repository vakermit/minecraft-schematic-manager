"""Block-state-aware rotation for directional Minecraft blocks.

Rotates directional properties (facing, axis, rotation, shape) to match
the spatial rotation applied to block positions.
"""

from __future__ import annotations


# ── Rotation tables ──────────────────────────────────────────────────────────

# facing (4-directional NSEW) — one 90° CW step per axis
FACING_4_Y: dict[str, str] = {
    "north": "east", "east": "south", "south": "west", "west": "north",
}
FACING_4_X: dict[str, str] = {
    "north": "down", "down": "south", "south": "up", "up": "north",
    "east": "east", "west": "west",
}
FACING_4_Z: dict[str, str] = {
    "east": "down", "down": "west", "west": "up", "up": "east",
    "north": "north", "south": "south",
}

# facing (6-directional: NSEW + up/down) — one 90° CW step per axis
FACING_6_Y: dict[str, str] = {
    "north": "east", "east": "south", "south": "west", "west": "north",
    "up": "up", "down": "down",
}
FACING_6_X: dict[str, str] = {
    "north": "down", "down": "south", "south": "up", "up": "north",
    "east": "east", "west": "west",
}
FACING_6_Z: dict[str, str] = {
    "east": "down", "down": "west", "west": "up", "up": "east",
    "north": "north", "south": "south",
}

# axis property (logs, pillars) — one 90° CW step
AXIS_Y: dict[str, str] = {"x": "z", "z": "x", "y": "y"}
AXIS_X: dict[str, str] = {"y": "z", "z": "y", "x": "x"}
AXIS_Z: dict[str, str] = {"x": "y", "y": "x", "z": "z"}

# All facing values that indicate a 6-directional block
_6DIR_VALUES = frozenset({"up", "down", "north", "south", "east", "west"})
_4DIR_VALUES = frozenset({"north", "south", "east", "west"})


# ── Parsing ──────────────────────────────────────────────────────────────────

def _parse_block_state(state: str) -> tuple[str, dict[str, str]]:
    """Parse "minecraft:oak_stairs[facing=north,half=bottom]" into (name, {props})."""
    if "[" not in state:
        return state, {}
    bracket_idx = state.index("[")
    name = state[:bracket_idx]
    props_str = state[bracket_idx + 1:].rstrip("]")
    props: dict[str, str] = {}
    if props_str:
        for pair in props_str.split(","):
            key, value = pair.split("=", 1)
            props[key.strip()] = value.strip()
    return name, props


def _serialize_block_state(name: str, props: dict[str, str]) -> str:
    """Reverse of _parse_block_state — produces canonical sorted property string."""
    if not props:
        return name
    props_str = ",".join(f"{k}={v}" for k, v in sorted(props.items()))
    return f"{name}[{props_str}]"


# ── Core rotation logic ──────────────────────────────────────────────────────

def _apply_facing_rotation(value: str, axis: str, steps: int) -> str:
    """Rotate a facing value by the given number of 90° steps on the given axis."""
    # Determine if this is a 6-directional facing or 4-directional
    is_6dir = value in ("up", "down") or value in _4DIR_VALUES

    if axis == "y":
        table = FACING_6_Y if is_6dir else FACING_4_Y
    elif axis == "x":
        table = FACING_6_X if is_6dir else FACING_4_X
    else:
        table = FACING_6_Z if is_6dir else FACING_4_Z

    result = value
    for _ in range(steps % 4):
        result = table.get(result, result)
    return result


def _apply_axis_rotation(value: str, rotation_axis: str, steps: int) -> str:
    """Rotate an axis property value (x/y/z) by the given steps."""
    if rotation_axis == "y":
        table = AXIS_Y
    elif rotation_axis == "x":
        table = AXIS_X
    else:
        table = AXIS_Z

    result = value
    for _ in range(steps % 4):
        result = table.get(result, result)
    return result


def _apply_rotation_prop(value: str, axis: str, steps: int) -> str:
    """Rotate the 'rotation' property (0-15 standing signs) by steps on Y-axis only."""
    if axis != "y":
        return value
    try:
        rot_val = int(value)
    except ValueError:
        return value
    new_val = (rot_val + 4 * steps) % 16
    return str(new_val)


def _apply_shape_rotation(value: str, axis: str, steps: int) -> str:
    """Rotate stair shape property — swap left/right on odd Y-axis steps."""
    if axis != "y":
        return value
    if steps % 2 == 0:
        return value
    # Odd number of steps: swap left <-> right
    swap_map = {
        "inner_left": "inner_right",
        "inner_right": "inner_left",
        "outer_left": "outer_right",
        "outer_right": "outer_left",
        "straight": "straight",
    }
    return swap_map.get(value, value)


# ── Public API ───────────────────────────────────────────────────────────────

def rotate_block_state(block_state: str, axis: str, steps: int) -> str:
    """Rotate a block state string's directional properties.

    Args:
        block_state: full string like "minecraft:oak_stairs[facing=north,half=bottom,shape=straight]"
        axis: 'x', 'y', or 'z' (case-insensitive)
        steps: number of 90-degree clockwise rotations (1-3)

    Returns:
        The block state with directional properties rotated.
        Non-directional properties (waterlogged, powered, etc.) pass through unchanged.
        Blocks with no properties return unchanged.
    """
    axis = axis.lower()
    steps = steps % 4
    if steps == 0:
        return block_state

    name, props = _parse_block_state(block_state)
    if not props:
        return block_state

    new_props = dict(props)

    # Rotate 'facing' property
    if "facing" in new_props:
        new_props["facing"] = _apply_facing_rotation(new_props["facing"], axis, steps)

    # Rotate 'axis' property (logs, pillars)
    if "axis" in new_props:
        new_props["axis"] = _apply_axis_rotation(new_props["axis"], axis, steps)

    # Rotate 'rotation' property (standing signs, 0-15)
    if "rotation" in new_props:
        new_props["rotation"] = _apply_rotation_prop(new_props["rotation"], axis, steps)

    # Rotate 'shape' property (stairs)
    if "shape" in new_props:
        new_props["shape"] = _apply_shape_rotation(new_props["shape"], axis, steps)

    return _serialize_block_state(name, new_props)
