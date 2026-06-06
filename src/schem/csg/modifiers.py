"""Modifiers that transform sets of block positions."""

from __future__ import annotations

import math


def hollow(
    positions: set[tuple[int, int, int]], thickness: int = 1
) -> set[tuple[int, int, int]]:
    """Remove interior blocks, keeping only the shell.

    A position is "interior" if every block within Manhattan distance
    `thickness` is also filled. Interior positions are removed.
    """
    if thickness < 1:
        return positions

    interior: set[tuple[int, int, int]] = set()

    for pos in positions:
        x, y, z = pos
        is_interior = True
        for dx in range(-thickness, thickness + 1):
            if not is_interior:
                break
            for dy in range(-thickness, thickness + 1):
                if not is_interior:
                    break
                for dz in range(-thickness, thickness + 1):
                    if abs(dx) + abs(dy) + abs(dz) > thickness:
                        continue
                    neighbor = (x + dx, y + dy, z + dz)
                    if neighbor not in positions:
                        is_interior = False
                        break

        if is_interior:
            interior.add(pos)

    return positions - interior


def translate(
    positions: set[tuple[int, int, int]], dx: int, dy: int, dz: int
) -> set[tuple[int, int, int]]:
    """Shift all positions by (dx, dy, dz)."""
    return {(x + dx, y + dy, z + dz) for x, y, z in positions}


def rotate(
    positions: set[tuple[int, int, int]], axis: str, degrees: int
) -> set[tuple[int, int, int]]:
    """Rotate positions around an axis by the given degrees (90-degree increments).

    Axis: 'x', 'y', or 'z'. Degrees must be a multiple of 90.
    """
    if degrees % 90 != 0:
        raise ValueError(f"Rotation must be a multiple of 90 degrees, got {degrees}")

    # Normalize to 0-270
    steps = (degrees // 90) % 4
    if steps == 0:
        return positions

    result = positions
    for _ in range(steps):
        result = _rotate_90(result, axis)
    return result


def _rotate_90(
    positions: set[tuple[int, int, int]], axis: str
) -> set[tuple[int, int, int]]:
    """Rotate 90 degrees clockwise around the given axis."""
    if axis == "y":
        return {(z, y, -x) for x, y, z in positions}
    elif axis == "x":
        return {(x, -z, y) for x, y, z in positions}
    elif axis == "z":
        return {(-y, x, z) for x, y, z in positions}
    else:
        raise ValueError(f"Unknown rotation axis: '{axis}'")


def mirror(
    positions: set[tuple[int, int, int]], axis: str
) -> set[tuple[int, int, int]]:
    """Mirror (reflect) positions across the given axis plane."""
    if axis == "x":
        return {(-x, y, z) for x, y, z in positions}
    elif axis == "y":
        return {(x, -y, z) for x, y, z in positions}
    elif axis == "z":
        return {(x, y, -z) for x, y, z in positions}
    else:
        raise ValueError(f"Unknown mirror axis: '{axis}'")


def replace(
    positions: set[tuple[int, int, int]],
    old_block: str,
    new_block: str,
    block_map: dict[tuple[int, int, int], str],
) -> dict[tuple[int, int, int], str]:
    """Replace one block type with another in the block map.

    Returns a new block map with replacements applied for positions
    that match old_block.
    """
    result = dict(block_map)
    for pos in positions:
        if pos in result and result[pos] == old_block:
            result[pos] = new_block
    return result


def apply_modifier(
    name: str,
    positions: set[tuple[int, int, int]],
    args: list[str],
    block: str | None = None,
    block_map: dict[tuple[int, int, int], str] | None = None,
) -> tuple[set[tuple[int, int, int]], dict[tuple[int, int, int], str] | None]:
    """Apply a named modifier to a set of positions.

    Returns (new_positions, optional_new_block_map).
    """
    if name == "hollow":
        thickness = int(args[0]) if args else 1
        return hollow(positions, thickness), block_map

    elif name == "translate":
        if len(args) < 3:
            raise ValueError("translate requires 3 arguments: dx dy dz")
        dx, dy, dz = int(args[0]), int(args[1]), int(args[2])
        new_positions = translate(positions, dx, dy, dz)
        # Also translate block_map keys if present
        new_bmap: dict[tuple[int, int, int], str] | None = None
        if block_map is not None:
            new_bmap = {
                (x + dx, y + dy, z + dz): v
                for (x, y, z), v in block_map.items()
                if (x, y, z) in positions
            }
            # Add entries for positions not in block_map
            for pos in new_positions:
                if pos not in (new_bmap or {}):
                    old_pos = (pos[0] - dx, pos[1] - dy, pos[2] - dz)
                    if block_map and old_pos in block_map:
                        new_bmap[pos] = block_map[old_pos]
        return new_positions, new_bmap

    elif name == "rotate":
        if len(args) < 2:
            raise ValueError("rotate requires 2 arguments: axis degrees")
        axis = args[0]
        degrees = int(args[1])
        return rotate(positions, axis, degrees), block_map

    elif name == "mirror":
        if len(args) < 1:
            raise ValueError("mirror requires 1 argument: axis")
        axis = args[0]
        return mirror(positions, axis), block_map

    elif name == "replace":
        if len(args) < 2:
            raise ValueError("replace requires 2 arguments: old_block new_block")
        old_blk, new_blk = args[0], args[1]
        if block_map is not None:
            new_bmap = replace(positions, old_blk, new_blk, block_map)
            return positions, new_bmap
        return positions, block_map

    else:
        raise ValueError(f"Unknown modifier: '{name}'")
