"""Schematic manipulation operations — pure functions returning new Schematics."""

from __future__ import annotations

from .block_rotation import rotate_block_state
from .schematic import Schematic


def _is_air(block_name: str) -> bool:
    """Check if a block name represents air."""
    return block_name in ("minecraft:air", "minecraft:cave_air", "minecraft:void_air", "air")


def trim(schematic: Schematic) -> Schematic:
    """Remove air padding — find bounding box of non-air blocks, crop to it.

    If the schematic is entirely air, returns a 1x1x1 air schematic.
    """
    min_x, min_y, min_z = schematic.width, schematic.height, schematic.length
    max_x, max_y, max_z = -1, -1, -1

    for y in range(schematic.height):
        for z in range(schematic.length):
            for x in range(schematic.width):
                idx = y * schematic.length * schematic.width + z * schematic.width + x
                block_name = schematic.palette.get(schematic.blocks[idx], "minecraft:air")
                if not _is_air(block_name):
                    min_x = min(min_x, x)
                    min_y = min(min_y, y)
                    min_z = min(min_z, z)
                    max_x = max(max_x, x)
                    max_y = max(max_y, y)
                    max_z = max(max_z, z)

    # All air — return 1x1x1 air schematic
    if max_x == -1:
        return Schematic(
            width=1,
            height=1,
            length=1,
            palette={0: "minecraft:air"},
            blocks=bytearray(1),
            block_entities={},
        )

    return crop(schematic, min_x, min_y, min_z, max_x, max_y, max_z)


def crop(
    schematic: Schematic,
    x1: int,
    y1: int,
    z1: int,
    x2: int,
    y2: int,
    z2: int,
) -> Schematic:
    """Extract a sub-region. Coordinates are inclusive.

    Out-of-bounds coordinates are clamped to the schematic dimensions.
    """
    # Clamp coordinates to valid range
    x1 = max(0, min(x1, schematic.width - 1))
    y1 = max(0, min(y1, schematic.height - 1))
    z1 = max(0, min(z1, schematic.length - 1))
    x2 = max(0, min(x2, schematic.width - 1))
    y2 = max(0, min(y2, schematic.height - 1))
    z2 = max(0, min(z2, schematic.length - 1))

    # Ensure min <= max
    if x1 > x2:
        x1, x2 = x2, x1
    if y1 > y2:
        y1, y2 = y2, y1
    if z1 > z2:
        z1, z2 = z2, z1

    new_width = x2 - x1 + 1
    new_height = y2 - y1 + 1
    new_length = z2 - z1 + 1

    # Build a new palette from only the blocks actually present in the crop region
    old_to_new: dict[int, int] = {}
    new_palette: dict[int, str] = {}
    next_id = 0

    new_blocks = bytearray(new_width * new_height * new_length)

    for ny, oy in enumerate(range(y1, y2 + 1)):
        for nz, oz in enumerate(range(z1, z2 + 1)):
            for nx, ox in enumerate(range(x1, x2 + 1)):
                old_idx = oy * schematic.length * schematic.width + oz * schematic.width + ox
                old_palette_id = schematic.blocks[old_idx]

                if old_palette_id not in old_to_new:
                    old_to_new[old_palette_id] = next_id
                    new_palette[next_id] = schematic.palette.get(
                        old_palette_id, "minecraft:air"
                    )
                    next_id += 1

                new_idx = ny * new_length * new_width + nz * new_width + nx
                new_blocks[new_idx] = old_to_new[old_palette_id]

    # Transfer block entities within the cropped region
    new_block_entities: dict[tuple[int, int, int], dict] = {}
    for (bx, by, bz), data in schematic.block_entities.items():
        if x1 <= bx <= x2 and y1 <= by <= y2 and z1 <= bz <= z2:
            new_pos = (bx - x1, by - y1, bz - z1)
            new_block_entities[new_pos] = data.copy()

    return Schematic(
        width=new_width,
        height=new_height,
        length=new_length,
        palette=new_palette,
        blocks=new_blocks,
        block_entities=new_block_entities,
    )


def merge(
    base: Schematic,
    overlay: Schematic,
    dx: int = 0,
    dy: int = 0,
    dz: int = 0,
) -> Schematic:
    """Overlay B onto A at offset (dx, dy, dz).

    Non-air blocks from overlay replace base blocks.
    Resulting dimensions expand to fit both schematics.
    """
    # Calculate output dimensions (support negative offsets)
    out_min_x = min(0, dx)
    out_min_y = min(0, dy)
    out_min_z = min(0, dz)
    out_max_x = max(base.width, dx + overlay.width)
    out_max_y = max(base.height, dy + overlay.height)
    out_max_z = max(base.length, dz + overlay.length)

    new_width = out_max_x - out_min_x
    new_height = out_max_y - out_min_y
    new_length = out_max_z - out_min_z

    # Offsets to map base and overlay coords into the output space
    base_offset_x = -out_min_x
    base_offset_y = -out_min_y
    base_offset_z = -out_min_z
    overlay_offset_x = dx - out_min_x
    overlay_offset_y = dy - out_min_y
    overlay_offset_z = dz - out_min_z

    # Build unified palette
    new_palette: dict[int, str] = {}
    next_id = 0
    block_name_to_id: dict[str, int] = {}

    def get_palette_id(name: str) -> int:
        nonlocal next_id
        if name in block_name_to_id:
            return block_name_to_id[name]
        pid = next_id
        new_palette[pid] = name
        block_name_to_id[name] = pid
        next_id += 1
        return pid

    # Ensure air is in the palette (for filling empty space)
    air_id = get_palette_id("minecraft:air")

    new_blocks = bytearray(new_width * new_height * new_length)
    # Fill with air initially (bytearray is already 0, and air_id is 0)

    # Copy base blocks into output
    for y in range(base.height):
        for z in range(base.length):
            for x in range(base.width):
                old_idx = y * base.length * base.width + z * base.width + x
                block_name = base.palette.get(base.blocks[old_idx], "minecraft:air")
                pid = get_palette_id(block_name)
                ox = x + base_offset_x
                oy = y + base_offset_y
                oz = z + base_offset_z
                new_idx = oy * new_length * new_width + oz * new_width + ox
                new_blocks[new_idx] = pid

    # Overlay non-air blocks
    for y in range(overlay.height):
        for z in range(overlay.length):
            for x in range(overlay.width):
                old_idx = y * overlay.length * overlay.width + z * overlay.width + x
                block_name = overlay.palette.get(overlay.blocks[old_idx], "minecraft:air")
                if _is_air(block_name):
                    continue
                pid = get_palette_id(block_name)
                ox = x + overlay_offset_x
                oy = y + overlay_offset_y
                oz = z + overlay_offset_z
                new_idx = oy * new_length * new_width + oz * new_width + ox
                new_blocks[new_idx] = pid

    # Transfer block entities from base (shifted)
    new_block_entities: dict[tuple[int, int, int], dict] = {}
    for (bx, by, bz), data in base.block_entities.items():
        new_pos = (bx + base_offset_x, by + base_offset_y, bz + base_offset_z)
        new_block_entities[new_pos] = data.copy()

    # Transfer block entities from overlay (shifted); overlay wins on collision
    for (bx, by, bz), data in overlay.block_entities.items():
        new_pos = (bx + overlay_offset_x, by + overlay_offset_y, bz + overlay_offset_z)
        new_block_entities[new_pos] = data.copy()

    return Schematic(
        width=new_width,
        height=new_height,
        length=new_length,
        palette=new_palette,
        blocks=new_blocks,
        block_entities=new_block_entities,
    )


def replace_blocks(schematic: Schematic, old_block: str, new_block: str) -> Schematic:
    """Replace all occurrences of old_block with new_block. Returns new Schematic.

    Handles partial namespace: if old_block doesn't start with "minecraft:",
    the prefix is added for matching. Matches exactly — "stone" matches
    "minecraft:stone" but NOT "minecraft:stone_bricks".
    """
    # Normalize block names for matching
    old_match = old_block if ":" in old_block else f"minecraft:{old_block}"
    new_name = new_block if ":" in new_block else f"minecraft:{new_block}"

    # Find which palette IDs match the old block (exact match on base name,
    # but allow block states like minecraft:stone[key=val])
    old_base = old_match.split("[")[0]
    matching_ids: set[int] = set()
    for pid, name in schematic.palette.items():
        name_base = name.split("[")[0]
        if name_base == old_base:
            matching_ids.add(pid)

    if not matching_ids:
        # Nothing to replace — return a copy
        return Schematic(
            width=schematic.width,
            height=schematic.height,
            length=schematic.length,
            palette=dict(schematic.palette),
            blocks=bytearray(schematic.blocks),
            block_entities={pos: data.copy() for pos, data in schematic.block_entities.items()},
        )

    # Build new palette: replace matched entries with new_name (preserving states if present)
    new_palette: dict[int, str] = {}
    for pid, name in schematic.palette.items():
        if pid in matching_ids:
            # If the original had block states and old_block didn't specify states,
            # preserve them on the new block
            if "[" in name and "[" not in old_match:
                states_part = name[name.index("["):]
                new_palette[pid] = new_name + states_part
            else:
                new_palette[pid] = new_name
        else:
            new_palette[pid] = name

    # Deduplicate palette: if multiple IDs now map to the same block name,
    # remap the blocks array
    name_to_canonical_id: dict[str, int] = {}
    remap: dict[int, int] = {}
    final_palette: dict[int, str] = {}
    next_id = 0

    for pid in sorted(new_palette.keys()):
        name = new_palette[pid]
        if name in name_to_canonical_id:
            remap[pid] = name_to_canonical_id[name]
        else:
            name_to_canonical_id[name] = next_id
            remap[pid] = next_id
            final_palette[next_id] = name
            next_id += 1

    new_blocks = bytearray(len(schematic.blocks))
    for i, b in enumerate(schematic.blocks):
        new_blocks[i] = remap[b]

    return Schematic(
        width=schematic.width,
        height=schematic.height,
        length=schematic.length,
        palette=final_palette,
        blocks=new_blocks,
        block_entities={pos: data.copy() for pos, data in schematic.block_entities.items()},
    )


def rotate(schematic: Schematic, axis: str, degrees: int) -> Schematic:
    """Rotate 90-degree increments around an axis.

    Axis must be 'x', 'y', or 'z' (case-insensitive).
    Degrees must be a multiple of 90.

    Y-axis 90 CW (looking down): new_x = length-1-z, new_z = x, width<->length swap
    X-axis 90 CW (looking from +X): new_y = length-1-z, new_z = y, height<->length swap
    Z-axis 90 CW (looking from +Z): new_x = height-1-y, new_y = x, width<->height swap
    """
    axis = axis.lower()
    if axis not in ("x", "y", "z"):
        raise ValueError(f"Axis must be 'x', 'y', or 'z', got '{axis}'")

    degrees = degrees % 360
    if degrees == 0:
        return Schematic(
            width=schematic.width,
            height=schematic.height,
            length=schematic.length,
            palette=dict(schematic.palette),
            blocks=bytearray(schematic.blocks),
            block_entities={pos: data.copy() for pos, data in schematic.block_entities.items()},
        )

    if degrees % 90 != 0:
        raise ValueError(f"Degrees must be a multiple of 90, got {degrees}")

    # Apply 90-degree rotation N times
    result = schematic
    for _ in range(degrees // 90):
        result = _rotate_90(result, axis)

    return result


def _rotate_90(schematic: Schematic, axis: str) -> Schematic:
    """Perform a single 90-degree clockwise rotation around the given axis."""
    w, h, l = schematic.width, schematic.height, schematic.length

    if axis == "y":
        # Y-axis 90 CW: new_x = l-1-z, new_z = x; dims: width=l, height=h, length=w
        new_w, new_h, new_l = l, h, w
    elif axis == "x":
        # X-axis 90 CW: new_y = l-1-z, new_z = y; dims: width=w, height=l, length=h
        new_w, new_h, new_l = w, l, h
    else:  # z
        # Z-axis 90 CW: new_x = h-1-y, new_y = x; dims: width=h, height=w, length=l
        new_w, new_h, new_l = h, w, l

    new_blocks = bytearray(new_w * new_h * new_l)

    for y in range(h):
        for z in range(l):
            for x in range(w):
                old_idx = y * l * w + z * w + x
                palette_id = schematic.blocks[old_idx]

                if axis == "y":
                    nx, ny, nz = l - 1 - z, y, x
                elif axis == "x":
                    nx, ny, nz = x, l - 1 - z, y
                else:  # z
                    nx, ny, nz = h - 1 - y, x, z

                new_idx = ny * new_l * new_w + nz * new_w + nx
                new_blocks[new_idx] = palette_id

    # Transform block entity positions
    new_block_entities: dict[tuple[int, int, int], dict] = {}
    for (bx, by, bz), data in schematic.block_entities.items():
        if axis == "y":
            nx, ny, nz = l - 1 - bz, by, bx
        elif axis == "x":
            nx, ny, nz = bx, l - 1 - bz, by
        else:  # z
            nx, ny, nz = h - 1 - by, bx, bz
        new_block_entities[(nx, ny, nz)] = data.copy()

    # Rotate palette block states to match the spatial rotation
    new_palette: dict[int, str] = {}
    for idx, state in schematic.palette.items():
        new_palette[idx] = rotate_block_state(state, axis, 1)

    return Schematic(
        width=new_w,
        height=new_h,
        length=new_l,
        palette=new_palette,
        blocks=new_blocks,
        block_entities=new_block_entities,
    )


def mirror(schematic: Schematic, axis: str) -> Schematic:
    """Mirror across an axis plane.

    x: flip x coordinates (left-right mirror)
    y: flip y coordinates (top-bottom mirror)
    z: flip z coordinates (front-back mirror)
    """
    axis = axis.lower()
    if axis not in ("x", "y", "z"):
        raise ValueError(f"Axis must be 'x', 'y', or 'z', got '{axis}'")

    w, h, l = schematic.width, schematic.height, schematic.length
    new_blocks = bytearray(w * h * l)

    for y in range(h):
        for z in range(l):
            for x in range(w):
                old_idx = y * l * w + z * w + x

                if axis == "x":
                    nx, ny, nz = w - 1 - x, y, z
                elif axis == "y":
                    nx, ny, nz = x, h - 1 - y, z
                else:  # z
                    nx, ny, nz = x, y, l - 1 - z

                new_idx = ny * l * w + nz * w + nx
                new_blocks[new_idx] = schematic.blocks[old_idx]

    # Transform block entity positions
    new_block_entities: dict[tuple[int, int, int], dict] = {}
    for (bx, by, bz), data in schematic.block_entities.items():
        if axis == "x":
            new_pos = (w - 1 - bx, by, bz)
        elif axis == "y":
            new_pos = (bx, h - 1 - by, bz)
        else:  # z
            new_pos = (bx, by, l - 1 - bz)
        new_block_entities[new_pos] = data.copy()

    return Schematic(
        width=w,
        height=h,
        length=l,
        palette=dict(schematic.palette),
        blocks=new_blocks,
        block_entities=new_block_entities,
    )


def stack(schematic: Schematic, count: int, axis: str, gap: int = 0) -> Schematic:
    """Tile a schematic N times along an axis with an optional gap (air blocks between copies).

    Args:
        schematic: Source schematic to tile.
        count: Number of copies (1 = just the original, 2 = original + 1 copy, etc.).
        axis: 'x', 'y', or 'z' (case-insensitive).
        gap: Number of air blocks inserted between each copy.

    Returns:
        A new Schematic with the tiled result.

    Raises:
        ValueError: If axis is invalid or count < 1.
    """
    axis = axis.lower()
    if axis not in ("x", "y", "z"):
        raise ValueError(f"Axis must be 'x', 'y', or 'z', got '{axis}'")
    if count < 1:
        raise ValueError(f"Count must be >= 1, got {count}")

    w, h, l = schematic.width, schematic.height, schematic.length

    # Calculate new dimensions
    if axis == "x":
        new_w = w * count + gap * (count - 1)
        new_h = h
        new_l = l
    elif axis == "y":
        new_w = w
        new_h = h * count + gap * (count - 1)
        new_l = l
    else:  # z
        new_w = w
        new_h = h
        new_l = l * count + gap * (count - 1)

    # Ensure air is in the palette for gaps
    new_palette = dict(schematic.palette)
    air_id: int | None = None
    for pid, name in new_palette.items():
        if _is_air(name):
            air_id = pid
            break
    if air_id is None:
        air_id = max(new_palette.keys(), default=-1) + 1
        new_palette[air_id] = "minecraft:air"

    new_blocks = bytearray([air_id] * (new_w * new_h * new_l))
    new_block_entities: dict[tuple[int, int, int], dict] = {}

    for copy_idx in range(count):
        # Calculate offset for this copy along the stacking axis
        if axis == "x":
            offset_x = copy_idx * (w + gap)
            offset_y = 0
            offset_z = 0
        elif axis == "y":
            offset_x = 0
            offset_y = copy_idx * (h + gap)
            offset_z = 0
        else:  # z
            offset_x = 0
            offset_y = 0
            offset_z = copy_idx * (l + gap)

        # Copy blocks
        for y in range(h):
            for z in range(l):
                for x in range(w):
                    old_idx = y * l * w + z * w + x
                    nx = x + offset_x
                    ny = y + offset_y
                    nz = z + offset_z
                    new_idx = ny * new_l * new_w + nz * new_w + nx
                    new_blocks[new_idx] = schematic.blocks[old_idx]

        # Copy block entities with offset
        for (bx, by, bz), data in schematic.block_entities.items():
            new_pos = (bx + offset_x, by + offset_y, bz + offset_z)
            new_block_entities[new_pos] = data.copy()

    return Schematic(
        width=new_w,
        height=new_h,
        length=new_l,
        palette=new_palette,
        blocks=new_blocks,
        block_entities=new_block_entities,
    )
