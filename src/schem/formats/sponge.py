"""Sponge Schematic format (.schem) v2/v3 reader/writer."""

from __future__ import annotations

from pathlib import Path

import nbtlib

from schem.core.schematic import Schematic


def _read_varint(data: bytes, offset: int) -> tuple[int, int]:
    """Read a variable-length integer from byte data. Returns (value, new_offset)."""
    value = 0
    shift = 0
    while True:
        if offset >= len(data):
            raise ValueError("Unexpected end of data while reading varint")
        byte = data[offset]
        offset += 1
        value |= (byte & 0x7F) << shift
        if (byte & 0x80) == 0:
            break
        shift += 7
        if shift > 35:
            raise ValueError("Varint too large")
    return value, offset


def _write_varint(value: int) -> bytes:
    """Encode an integer as a variable-length byte sequence."""
    result = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value != 0:
            byte |= 0x80
        result.append(byte)
        if value == 0:
            break
    return bytes(result)


class SpongeFormat:
    """Reader/writer for Sponge Schematic format v2/v3.

    Format spec (v2):
    - Root: 'Schematic' compound
    - Version: 2, DataVersion: int, Width/Height/Length: short
    - Palette: compound mapping block state strings to int IDs
    - BlockData: byte array of varint-encoded palette indices
    - BlockEntities: list of compounds with Id, Pos (int array), plus NBT
    - Index order: (y * length + z) * width + x
    """

    name: str = "sponge"
    extensions: list[str] = ["schem"]

    def read(self, path: Path) -> Schematic:
        """Read a Sponge schematic file."""
        nbt_file = nbtlib.load(path)

        # Sponge v2/v3 may have root as "Schematic" compound or be the root itself
        if "Schematic" in nbt_file:
            root = nbt_file["Schematic"]
        else:
            root = nbt_file

        width = int(root["Width"])
        height = int(root["Height"])
        length = int(root["Length"])

        # Read palette (string -> int in NBT, we need int -> string)
        nbt_palette = root["Palette"]
        palette: dict[int, str] = {}
        for block_state_str, palette_id in nbt_palette.items():
            palette[int(palette_id)] = block_state_str

        # Read block data (varint encoded)
        block_data_raw = bytes(root["BlockData"])
        total_blocks = width * height * length
        blocks = bytearray(total_blocks)

        offset = 0
        for i in range(total_blocks):
            value, offset = _read_varint(block_data_raw, offset)
            blocks[i] = value

        # Read block entities
        block_entities: dict[tuple[int, int, int], dict] = {}
        if "BlockEntities" in root:
            for be in root["BlockEntities"]:
                pos = be["Pos"]
                x, y, z = int(pos[0]), int(pos[1]), int(pos[2])
                data = {k: v for k, v in be.items() if k not in ("Pos", "Id")}
                data["Id"] = str(be["Id"]) if "Id" in be else ""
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
        """Write a schematic in Sponge v2 format."""
        # Build palette compound (string -> int)
        palette_compound = nbtlib.Compound(
            {
                block_str: nbtlib.Int(idx)
                for idx, block_str in schematic.palette.items()
            }
        )

        # Encode block data as varints
        block_data = bytearray()
        for b in schematic.blocks:
            block_data.extend(_write_varint(b))

        # Build block entities list
        be_list = nbtlib.List[nbtlib.Compound]()
        for (x, y, z), data in schematic.block_entities.items():
            be_compound = nbtlib.Compound(
                {
                    "Id": nbtlib.String(data.get("Id", "")),
                    "Pos": nbtlib.IntArray([x, y, z]),
                }
            )
            for k, v in data.items():
                if k not in ("Id", "Pos"):
                    be_compound[k] = nbtlib.String(str(v))
            be_list.append(be_compound)

        # Build root
        schematic_compound = nbtlib.Compound(
            {
                "Version": nbtlib.Int(2),
                "DataVersion": nbtlib.Int(3700),
                "Width": nbtlib.Short(schematic.width),
                "Height": nbtlib.Short(schematic.height),
                "Length": nbtlib.Short(schematic.length),
                "Palette": palette_compound,
                "PaletteMax": nbtlib.Int(len(schematic.palette)),
                "BlockData": nbtlib.ByteArray(block_data),
                "BlockEntities": be_list,
            }
        )

        root = nbtlib.Compound({"Schematic": schematic_compound})
        nbt_file = nbtlib.File(root, gzipped=True)
        nbt_file.save(path)

    def detect(self, path: Path) -> bool:
        """Detect if a file is Sponge format by checking for Version and Palette tags."""
        if not path.exists():
            return False
        try:
            nbt_file = nbtlib.load(path)
            root = nbt_file.get("Schematic", nbt_file)
            return "Version" in root and "Palette" in root and "BlockData" in root
        except Exception:
            return False
