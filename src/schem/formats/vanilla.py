"""Vanilla Minecraft structure format (.nbt) reader/writer."""

from __future__ import annotations

from pathlib import Path

import nbtlib

from schem.core.schematic import Schematic


class VanillaFormat:
    """Reader/writer for vanilla Minecraft structure files.

    Format spec:
    - Root compound with 'size' (list of 3 ints), 'palette' (list of compounds
      with 'Name' + optional 'Properties'), 'blocks' (list of compounds with
      'pos' [list of 3 ints], 'state' [int palette index], optional 'nbt').
    """

    name: str = "vanilla"
    extensions: list[str] = ["nbt"]

    def read(self, path: Path) -> Schematic:
        """Read a vanilla structure NBT file."""
        nbt_file = nbtlib.load(path)
        root = nbt_file

        # Extract dimensions from 'size' tag
        size = root["size"]
        width = int(size[0])
        height = int(size[1])
        length = int(size[2])

        # Build palette: list index -> block state string
        nbt_palette = root["palette"]
        palette: dict[int, str] = {}
        for i, entry in enumerate(nbt_palette):
            name = str(entry["Name"])
            if "Properties" in entry:
                props = ",".join(
                    f"{k}={v}" for k, v in sorted(dict(entry["Properties"]).items())
                )
                palette[i] = f"{name}[{props}]"
            else:
                palette[i] = name

        # Build block array in YZX order
        blocks = bytearray(width * height * length)
        block_entities: dict[tuple[int, int, int], dict] = {}

        for block_entry in root["blocks"]:
            pos = block_entry["pos"]
            x, y, z = int(pos[0]), int(pos[1]), int(pos[2])
            state = int(block_entry["state"])
            idx = y * length * width + z * width + x
            blocks[idx] = state

            if "nbt" in block_entry:
                be_data = dict(block_entry["nbt"])
                block_entities[(x, y, z)] = be_data

        return Schematic(
            width=width,
            height=height,
            length=length,
            palette=palette,
            blocks=blocks,
            block_entities=block_entities,
        )

    def write(self, schematic: Schematic, path: Path) -> None:
        """Write a schematic as a vanilla structure NBT file."""
        from schem.core.types import BlockState

        # Build palette list
        palette_list = nbtlib.List[nbtlib.Compound]()
        for i in range(len(schematic.palette)):
            block_str = schematic.palette[i]
            bs = BlockState.from_string(block_str)
            entry = nbtlib.Compound({"Name": nbtlib.String(bs.name)})
            if bs.properties:
                props = nbtlib.Compound(
                    {k: nbtlib.String(v) for k, v in bs.properties.items()}
                )
                entry["Properties"] = props
            palette_list.append(entry)

        # Build blocks list
        blocks_list = nbtlib.List[nbtlib.Compound]()
        for y in range(schematic.height):
            for z in range(schematic.length):
                for x in range(schematic.width):
                    idx = y * schematic.length * schematic.width + z * schematic.width + x
                    state = schematic.blocks[idx]
                    # Skip air blocks (palette index 0 if it's air)
                    block_name = schematic.palette.get(state, "minecraft:air")
                    if block_name == "minecraft:air":
                        continue

                    block_compound = nbtlib.Compound(
                        {
                            "pos": nbtlib.List[nbtlib.Int](
                                [nbtlib.Int(x), nbtlib.Int(y), nbtlib.Int(z)]
                            ),
                            "state": nbtlib.Int(state),
                        }
                    )

                    if (x, y, z) in schematic.block_entities:
                        be_nbt = nbtlib.Compound(
                            {
                                k: nbtlib.String(str(v))
                                for k, v in schematic.block_entities[(x, y, z)].items()
                            }
                        )
                        block_compound["nbt"] = be_nbt

                    blocks_list.append(block_compound)

        # Build size tag
        size = nbtlib.List[nbtlib.Int](
            [
                nbtlib.Int(schematic.width),
                nbtlib.Int(schematic.height),
                nbtlib.Int(schematic.length),
            ]
        )

        # Write file
        root = nbtlib.Compound(
            {
                "size": size,
                "palette": palette_list,
                "blocks": blocks_list,
                "DataVersion": nbtlib.Int(3700),
            }
        )
        nbt_file = nbtlib.File(root, gzipped=True)
        nbt_file.save(path)

    def detect(self, path: Path) -> bool:
        """Detect if a file is a vanilla structure by checking for 'size' and 'palette' tags."""
        if not path.exists():
            return False
        try:
            nbt_file = nbtlib.load(path)
            return "size" in nbt_file and "palette" in nbt_file and "blocks" in nbt_file
        except Exception:
            return False
