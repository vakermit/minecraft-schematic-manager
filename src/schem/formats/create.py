"""Create mod Schematic Cannon format reader/writer.

Create uses standard vanilla StructureTemplate .nbt format with minor
post-processing:
- Structure Void blocks are replaced with Air on export
- Super Glue entities are filtered out on export
- Files are gzip-compressed NBT

Since the underlying format is identical to vanilla structure files,
this delegates to VanillaFormat with Create-specific pre/post filters.
"""

from __future__ import annotations

from pathlib import Path

from schem.core.schematic import Schematic
from .vanilla import VanillaFormat


STRUCTURE_VOID = "minecraft:structure_void"
AIR = "minecraft:air"


class CreateFormat:
    """Reader/writer for Create mod's Schematic Cannon format.

    Create schematics are standard vanilla .nbt structure files. The only
    differences are cosmetic filtering applied during export (Structure Void
    becomes Air, Super Glue entities are stripped).
    """

    name: str = "create"
    extensions: list[str] = ["create"]

    def __init__(self) -> None:
        self._vanilla = VanillaFormat()

    def read(self, path: Path) -> Schematic:
        """Read a Create schematic (vanilla .nbt with Structure Void handling)."""
        return self._vanilla.read(path)

    def write(self, schematic: Schematic, path: Path) -> None:
        """Write a schematic in Create-compatible format.

        Replaces Structure Void with Air in the palette before writing.
        """
        filtered = self._filter_structure_voids(schematic)
        self._vanilla.write(filtered, path)

    def detect(self, path: Path) -> bool:
        """Detect Create format — same as vanilla structure detection."""
        return self._vanilla.detect(path)

    def _filter_structure_voids(self, schematic: Schematic) -> Schematic:
        """Replace Structure Void blocks with Air in the palette."""
        new_palette = dict(schematic.palette)
        for idx, block in new_palette.items():
            if block == STRUCTURE_VOID:
                new_palette[idx] = AIR
        return Schematic(
            width=schematic.width,
            height=schematic.height,
            length=schematic.length,
            palette=new_palette,
            blocks=bytearray(schematic.blocks),
            block_entities=dict(schematic.block_entities),
        )
