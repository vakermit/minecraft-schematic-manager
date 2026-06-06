"""BuildingGadgets2 format reader/writer.

Two sub-formats supported:

1. **Template format** (.bg) — used by Build Gadget templates:
   - `blockstatemap`: palette of deduplicated block states
   - `stateposlist`: list of compounds with packed-long pos + palette index

2. **Copy/Paste format** (.bgcp) — used by Copy-Paste Gadget world data:
   - `blockstatemap`: palette of deduplicated block states
   - `statelist`: int array indexing into palette (one per block in AABB)
   - `startpos`: compound with X, Y, Z of bounding box min corner
   - `endpos`: compound with X, Y, Z of bounding box max corner
   - Positions derived by iterating the AABB in XZY order

BlockPos.asLong() packing (Minecraft standard):
  long = ((x & 0x3FFFFFF) << 38) | ((z & 0x3FFFFFF) << 12) | (y & 0xFFF)

  x: 26 bits (signed, range -33554432 to 33554431)
  z: 26 bits (signed, range -33554432 to 33554431)
  y: 12 bits (signed, range -2048 to 2047)
"""

from __future__ import annotations

from pathlib import Path

import nbtlib

from schem.core.schematic import Schematic
from schem.core.types import BlockState


def _unpack_block_pos(packed: int) -> tuple[int, int, int]:
    """Unpack a BlockPos from a long value (Minecraft's BlockPos.asLong format)."""
    x = (packed >> 38) & 0x3FFFFFF
    z = (packed >> 12) & 0x3FFFFFF
    y = packed & 0xFFF

    if x >= 0x2000000:
        x -= 0x4000000
    if z >= 0x2000000:
        z -= 0x4000000
    if y >= 0x800:
        y -= 0x1000

    return (x, y, z)


def _pack_block_pos(x: int, y: int, z: int) -> int:
    """Pack a BlockPos into a long value (Minecraft's BlockPos.asLong format)."""
    return ((x & 0x3FFFFFF) << 38) | ((z & 0x3FFFFFF) << 12) | (y & 0xFFF)


def _parse_blockstatemap(state_map: nbtlib.List) -> list[str]:
    """Parse a blockstatemap list tag into block state strings."""
    palette_entries: list[str] = []
    for entry in state_map:
        if isinstance(entry, nbtlib.Compound):
            name = str(entry.get("Name", "minecraft:air"))
            if "Properties" in entry:
                props = ",".join(
                    f"{k}={v}"
                    for k, v in sorted(dict(entry["Properties"]).items())
                )
                palette_entries.append(f"{name}[{props}]")
            else:
                palette_entries.append(name)
        else:
            palette_entries.append(str(entry))
    return palette_entries


def _build_blockstatemap(schematic: Schematic) -> tuple[nbtlib.List, list[int]]:
    """Build a blockstatemap list tag from a schematic's palette (skipping air)."""
    palette_list = nbtlib.List[nbtlib.Compound]()
    palette_ids: list[int] = []
    for i in sorted(schematic.palette.keys()):
        block_str = schematic.palette[i]
        if block_str == "minecraft:air":
            continue
        bs = BlockState.from_string(block_str)
        entry = nbtlib.Compound({"Name": nbtlib.String(bs.name)})
        if bs.properties:
            props = nbtlib.Compound(
                {k: nbtlib.String(v) for k, v in bs.properties.items()}
            )
            entry["Properties"] = props
        palette_list.append(entry)
        palette_ids.append(i)
    return palette_list, palette_ids


class BuildGadgetFormat:
    """Reader/writer for BuildingGadgets2 template format.

    Templates use NBT with a deduplicated block state palette and
    positions encoded as packed longs.
    """

    name: str = "buildgadget"
    extensions: list[str] = ["bg"]

    def read(self, path: Path) -> Schematic:
        """Read a BuildingGadgets2 template file."""
        nbt_file = nbtlib.load(path)
        root = nbt_file

        palette_entries = _parse_blockstatemap(root["blockstatemap"]) if "blockstatemap" in root else []

        # Extract positions and state indices
        positions: list[tuple[int, int, int]] = []
        state_indices: list[int] = []

        if "stateposlist" in root:
            for entry in root["stateposlist"]:
                if "pos" in entry:
                    packed = int(entry["pos"])
                    pos = _unpack_block_pos(packed)
                    positions.append(pos)
                    state_indices.append(int(entry.get("state", 0)))
        elif "statelist" in root and "poslist" in root:
            for idx in root["statelist"]:
                state_indices.append(int(idx))
            for packed in root["poslist"]:
                positions.append(_unpack_block_pos(int(packed)))

        if not positions:
            return Schematic(width=1, height=1, length=1, palette={0: "minecraft:air"})

        # Normalize positions to start at origin
        min_x = min(p[0] for p in positions)
        min_y = min(p[1] for p in positions)
        min_z = min(p[2] for p in positions)
        max_x = max(p[0] for p in positions)
        max_y = max(p[1] for p in positions)
        max_z = max(p[2] for p in positions)

        width = max_x - min_x + 1
        height = max_y - min_y + 1
        length = max_z - min_z + 1

        # Build palette dict (0 = air, then template entries)
        palette: dict[int, str] = {0: "minecraft:air"}
        for i, entry in enumerate(palette_entries):
            palette[i + 1] = entry

        # Fill block array
        blocks = bytearray(width * height * length)
        for pos, state_idx in zip(positions, state_indices):
            x = pos[0] - min_x
            y = pos[1] - min_y
            z = pos[2] - min_z
            idx = y * length * width + z * width + x
            blocks[idx] = min(state_idx + 1, 255)

        return Schematic(
            width=width,
            height=height,
            length=length,
            palette=palette,
            blocks=blocks,
        )

    def write(self, schematic: Schematic, path: Path) -> None:
        """Write a schematic as a BuildingGadgets2 template."""
        palette_list, palette_ids = _build_blockstatemap(schematic)

        # Build state-position list (skip air blocks)
        statepos_list = nbtlib.List[nbtlib.Compound]()
        for y in range(schematic.height):
            for z in range(schematic.length):
                for x in range(schematic.width):
                    idx = y * schematic.length * schematic.width + z * schematic.width + x
                    state = schematic.blocks[idx]
                    block_name = schematic.palette.get(state, "minecraft:air")
                    if block_name == "minecraft:air":
                        continue

                    try:
                        palette_idx = palette_ids.index(state)
                    except ValueError:
                        continue

                    packed_pos = _pack_block_pos(x, y, z)
                    statepos_list.append(
                        nbtlib.Compound(
                            {
                                "pos": nbtlib.Long(packed_pos),
                                "state": nbtlib.Int(palette_idx),
                            }
                        )
                    )

        root = nbtlib.Compound(
            {
                "blockstatemap": palette_list,
                "stateposlist": statepos_list,
            }
        )
        nbt_file = nbtlib.File(root, gzipped=True)
        nbt_file.save(path)

    def detect(self, path: Path) -> bool:
        """Detect BuildGadgets2 template format by checking for stateposlist tag."""
        if not path.exists():
            return False
        try:
            nbt_file = nbtlib.load(path)
            return "stateposlist" in nbt_file and "blockstatemap" in nbt_file
        except Exception:
            return False


class BuildGadgetCopyPasteFormat:
    """Reader/writer for BuildingGadgets2 Copy-Paste Gadget format.

    The copy/paste format uses a bounding box (startpos/endpos) and a flat
    integer array (statelist) where each entry indexes into a blockstatemap
    palette. Positions are derived by iterating the AABB in XZY order
    (x increments fastest, then z, then y).

    NBT structure:
        blockstatemap: List[Compound] — palette entries (Name + Properties)
        statelist: IntArray — one palette index per position in AABB iteration
        startpos: Compound{X, Y, Z} — AABB min corner
        endpos: Compound{X, Y, Z} — AABB max corner
    """

    name: str = "bg-copypaste"
    extensions: list[str] = ["bgcp"]

    def read(self, path: Path) -> Schematic:
        """Read a BuildingGadgets2 copy/paste file."""
        nbt_file = nbtlib.load(path)
        root = nbt_file

        # Handle wrapper format (copypaste list with uuid entries)
        data = root
        if "copypaste" in root:
            cp_list = root["copypaste"]
            if len(cp_list) > 0:
                # Take the first entry's stateposlist compound
                entry = cp_list[0]
                if "stateposlist" in entry:
                    data = entry["stateposlist"]
                else:
                    data = entry

        palette_entries = _parse_blockstatemap(data["blockstatemap"]) if "blockstatemap" in data else []

        # Get bounding box
        if "startpos" not in data or "endpos" not in data:
            raise ValueError("Copy/paste format requires startpos and endpos tags")

        start = data["startpos"]
        end = data["endpos"]
        sx, sy, sz = int(start["X"]), int(start["Y"]), int(start["Z"])
        ex, ey, ez = int(end["X"]), int(end["Y"]), int(end["Z"])

        # Normalize so start <= end
        min_x, max_x = min(sx, ex), max(sx, ex)
        min_y, max_y = min(sy, ey), max(sy, ey)
        min_z, max_z = min(sz, ez), max(sz, ez)

        width = max_x - min_x + 1
        height = max_y - min_y + 1
        length = max_z - min_z + 1

        # Read state list (flat int array, one per AABB position in XZY order)
        state_indices: list[int] = []
        if "statelist" in data:
            for idx in data["statelist"]:
                state_indices.append(int(idx))

        # Build palette dict — index 0 in statelist means "air" (or first palette entry)
        # BG2 uses -1 for air in some versions, palette indices for blocks
        palette: dict[int, str] = {0: "minecraft:air"}
        for i, entry in enumerate(palette_entries):
            palette[i + 1] = entry

        # Fill block array — BG2 iterates XZY (x fastest, z next, y slowest)
        blocks = bytearray(width * height * length)
        i = 0
        for y in range(height):
            for z in range(length):
                for x in range(width):
                    if i < len(state_indices):
                        state_idx = state_indices[i]
                        if state_idx >= 0:
                            # +1 because our palette has air at 0
                            blocks[y * length * width + z * width + x] = min(state_idx + 1, 255)
                    i += 1

        return Schematic(
            width=width,
            height=height,
            length=length,
            palette=palette,
            blocks=blocks,
        )

    def write(self, schematic: Schematic, path: Path) -> None:
        """Write a schematic as a BuildingGadgets2 copy/paste file."""
        palette_list, palette_ids = _build_blockstatemap(schematic)

        # Build flat state list in XZY order
        # -1 = air, 0+ = palette index
        state_list: list[int] = []
        for y in range(schematic.height):
            for z in range(schematic.length):
                for x in range(schematic.width):
                    idx = y * schematic.length * schematic.width + z * schematic.width + x
                    state = schematic.blocks[idx]
                    block_name = schematic.palette.get(state, "minecraft:air")
                    if block_name == "minecraft:air":
                        state_list.append(-1)
                    else:
                        try:
                            palette_idx = palette_ids.index(state)
                            state_list.append(palette_idx)
                        except ValueError:
                            state_list.append(-1)

        startpos = nbtlib.Compound(
            {"X": nbtlib.Int(0), "Y": nbtlib.Int(0), "Z": nbtlib.Int(0)}
        )
        endpos = nbtlib.Compound(
            {
                "X": nbtlib.Int(schematic.width - 1),
                "Y": nbtlib.Int(schematic.height - 1),
                "Z": nbtlib.Int(schematic.length - 1),
            }
        )

        root = nbtlib.Compound(
            {
                "blockstatemap": palette_list,
                "statelist": nbtlib.IntArray(state_list),
                "startpos": startpos,
                "endpos": endpos,
            }
        )
        nbt_file = nbtlib.File(root, gzipped=True)
        nbt_file.save(path)

    def detect(self, path: Path) -> bool:
        """Detect BG2 copy/paste format by checking for startpos + statelist."""
        if not path.exists():
            return False
        try:
            nbt_file = nbtlib.load(path)
            if "startpos" in nbt_file and "statelist" in nbt_file:
                return True
            if "copypaste" in nbt_file:
                return True
            return False
        except Exception:
            return False
