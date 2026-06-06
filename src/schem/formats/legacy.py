"""Legacy WorldEdit .schematic format reader/writer."""

from __future__ import annotations

from pathlib import Path

import nbtlib

from schem.core.schematic import Schematic

# Mapping of legacy numeric block IDs to modern namespaced names.
# This is a subset covering the most common blocks. Full mapping would require
# a complete legacy ID table from Minecraft's history.
LEGACY_ID_MAP: dict[int, str] = {
    0: "minecraft:air",
    1: "minecraft:stone",
    2: "minecraft:grass_block",
    3: "minecraft:dirt",
    4: "minecraft:cobblestone",
    5: "minecraft:oak_planks",
    6: "minecraft:oak_sapling",
    7: "minecraft:bedrock",
    8: "minecraft:water",
    9: "minecraft:water",
    10: "minecraft:lava",
    11: "minecraft:lava",
    12: "minecraft:sand",
    13: "minecraft:gravel",
    14: "minecraft:gold_ore",
    15: "minecraft:iron_ore",
    16: "minecraft:coal_ore",
    17: "minecraft:oak_log",
    18: "minecraft:oak_leaves",
    19: "minecraft:sponge",
    20: "minecraft:glass",
    21: "minecraft:lapis_ore",
    22: "minecraft:lapis_block",
    23: "minecraft:dispenser",
    24: "minecraft:sandstone",
    25: "minecraft:note_block",
    35: "minecraft:white_wool",
    41: "minecraft:gold_block",
    42: "minecraft:iron_block",
    43: "minecraft:stone_slab",
    44: "minecraft:stone_slab",
    45: "minecraft:bricks",
    46: "minecraft:tnt",
    47: "minecraft:bookshelf",
    48: "minecraft:mossy_cobblestone",
    49: "minecraft:obsidian",
    50: "minecraft:torch",
    52: "minecraft:spawner",
    53: "minecraft:oak_stairs",
    54: "minecraft:chest",
    56: "minecraft:diamond_ore",
    57: "minecraft:diamond_block",
    58: "minecraft:crafting_table",
    60: "minecraft:farmland",
    61: "minecraft:furnace",
    65: "minecraft:ladder",
    66: "minecraft:rail",
    67: "minecraft:cobblestone_stairs",
    69: "minecraft:lever",
    73: "minecraft:redstone_ore",
    76: "minecraft:redstone_torch",
    77: "minecraft:stone_button",
    78: "minecraft:snow",
    79: "minecraft:ice",
    80: "minecraft:snow_block",
    81: "minecraft:cactus",
    82: "minecraft:clay",
    84: "minecraft:jukebox",
    85: "minecraft:oak_fence",
    86: "minecraft:pumpkin",
    87: "minecraft:netherrack",
    88: "minecraft:soul_sand",
    89: "minecraft:glowstone",
    98: "minecraft:stone_bricks",
    112: "minecraft:nether_bricks",
    121: "minecraft:end_stone",
    133: "minecraft:emerald_block",
    152: "minecraft:redstone_block",
    155: "minecraft:quartz_block",
    168: "minecraft:prismarine",
    169: "minecraft:sea_lantern",
    170: "minecraft:hay_block",
    179: "minecraft:red_sandstone",
}


def _legacy_id_to_modern(block_id: int, data: int) -> str:
    """Convert a legacy numeric block ID + data value to modern block name."""
    base = LEGACY_ID_MAP.get(block_id)
    if base is not None:
        return base
    # Fallback: generate a placeholder name
    return f"minecraft:legacy_{block_id}_{data}"


class LegacyFormat:
    """Reader/writer for legacy WorldEdit .schematic format.

    Format spec:
    - Root: 'Schematic' compound
    - Width/Height/Length: short, Materials: "Alpha"
    - Blocks: byte array (low 8 bits of block ID)
    - Data: byte array (4-bit metadata per block)
    - AddBlocks: optional byte array (high 4 bits for IDs > 255)
    - Index: (y * length + z) * width + x
    """

    name: str = "legacy"
    extensions: list[str] = ["schematic"]

    def read(self, path: Path) -> Schematic:
        """Read a legacy .schematic file."""
        nbt_file = nbtlib.load(path)
        root = nbt_file

        width = int(root["Width"])
        height = int(root["Height"])
        length = int(root["Length"])

        raw_blocks = bytes(root["Blocks"])
        raw_data = bytes(root["Data"])

        # Handle AddBlocks (high 4 bits for block IDs > 255)
        add_blocks: bytes | None = None
        if "AddBlocks" in root:
            add_blocks = bytes(root["AddBlocks"])

        total = width * height * length
        palette: dict[int, str] = {}
        blocks = bytearray(total)
        block_to_palette: dict[str, int] = {}

        for i in range(total):
            block_id = raw_blocks[i] & 0xFF
            data_val = raw_data[i] & 0x0F

            if add_blocks is not None:
                # Each byte in AddBlocks holds two 4-bit values
                if i % 2 == 0:
                    block_id |= (add_blocks[i // 2] & 0x0F) << 8
                else:
                    block_id |= (add_blocks[i // 2] & 0xF0) << 4

            modern_name = _legacy_id_to_modern(block_id, data_val)

            if modern_name not in block_to_palette:
                pid = len(block_to_palette)
                if pid > 255:
                    raise OverflowError(
                        "Legacy schematic has more than 255 unique block types"
                    )
                block_to_palette[modern_name] = pid
                palette[pid] = modern_name

            blocks[i] = block_to_palette[modern_name]

        # Read tile entities
        block_entities: dict[tuple[int, int, int], dict] = {}
        if "TileEntities" in root:
            for te in root["TileEntities"]:
                x = int(te.get("x", 0))
                y = int(te.get("y", 0))
                z = int(te.get("z", 0))
                data = {k: v for k, v in te.items() if k not in ("x", "y", "z")}
                block_entities[(x, y, z)] = data

        return Schematic(
            width=width,
            height=height,
            length=length,
            palette=palette,
            blocks=blocks,
            block_entities=block_entities,
        )

    def write(self, schematic: Schematic, path: Path) -> None:
        """Write a schematic in legacy format.

        Note: This performs a best-effort reverse mapping from modern block names
        to legacy numeric IDs. Blocks without a known reverse mapping get ID 1 (stone).
        """
        # Build reverse mapping: modern name -> legacy ID
        modern_to_legacy: dict[str, int] = {v: k for k, v in LEGACY_ID_MAP.items()}

        total = schematic.width * schematic.height * schematic.length
        raw_blocks = bytearray(total)
        raw_data = bytearray(total)

        for i in range(total):
            palette_idx = schematic.blocks[i]
            block_name = schematic.palette.get(palette_idx, "minecraft:air")
            legacy_id = modern_to_legacy.get(block_name, 1)  # Default to stone
            raw_blocks[i] = legacy_id & 0xFF
            raw_data[i] = 0  # Data values not reconstructable from modern names alone

        # Build tile entities
        te_list = nbtlib.List[nbtlib.Compound]()
        for (x, y, z), data in schematic.block_entities.items():
            te_compound = nbtlib.Compound(
                {
                    "x": nbtlib.Int(x),
                    "y": nbtlib.Int(y),
                    "z": nbtlib.Int(z),
                }
            )
            for k, v in data.items():
                te_compound[k] = nbtlib.String(str(v))
            te_list.append(te_compound)

        root = nbtlib.Compound(
            {
                "Width": nbtlib.Short(schematic.width),
                "Height": nbtlib.Short(schematic.height),
                "Length": nbtlib.Short(schematic.length),
                "Materials": nbtlib.String("Alpha"),
                "Blocks": nbtlib.ByteArray(raw_blocks),
                "Data": nbtlib.ByteArray(raw_data),
                "TileEntities": te_list,
            }
        )

        nbt_file = nbtlib.File(root, gzipped=True)
        nbt_file.save(path)

    def detect(self, path: Path) -> bool:
        """Detect if a file is a legacy schematic by checking for Materials tag."""
        if not path.exists():
            return False
        try:
            nbt_file = nbtlib.load(path)
            return "Materials" in nbt_file and "Blocks" in nbt_file
        except Exception:
            return False
