"""Internal schematic representation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Schematic:
    """Universal internal representation of a Minecraft schematic.

    Blocks are stored as palette-indexed values in YZX order:
        index = y * length * width + z * width + x

    The palette maps integer indices to block state strings like
    "minecraft:stone_bricks[facing=north]".
    """

    width: int
    height: int
    length: int
    palette: dict[int, str] = field(default_factory=dict)
    blocks: bytearray = field(default_factory=bytearray)
    block_entities: dict[tuple[int, int, int], dict[str, Any]] = field(
        default_factory=dict
    )

    def __post_init__(self) -> None:
        expected_size = self.width * self.height * self.length
        if len(self.blocks) == 0:
            self.blocks = bytearray(expected_size)
        if len(self.blocks) != expected_size:
            raise ValueError(
                f"Block array size {len(self.blocks)} does not match "
                f"dimensions {self.width}x{self.height}x{self.length} "
                f"(expected {expected_size})"
            )

    def index(self, x: int, y: int, z: int) -> int:
        """Convert (x, y, z) coordinates to the linear block array index."""
        if not (0 <= x < self.width and 0 <= y < self.height and 0 <= z < self.length):
            raise IndexError(
                f"Coordinates ({x}, {y}, {z}) out of bounds for "
                f"{self.width}x{self.height}x{self.length} schematic"
            )
        return y * self.length * self.width + z * self.width + x

    def get_block(self, x: int, y: int, z: int) -> str:
        """Get the block state string at the given position."""
        idx = self.index(x, y, z)
        palette_id = self.blocks[idx]
        return self.palette.get(palette_id, "minecraft:air")

    def set_block(self, x: int, y: int, z: int, block: str) -> None:
        """Set a block at the given position, adding to palette if needed."""
        palette_id = self._get_or_add_palette(block)
        idx = self.index(x, y, z)
        self.blocks[idx] = palette_id

    def _get_or_add_palette(self, block: str) -> int:
        """Get the palette index for a block, adding it if not present."""
        for pid, name in self.palette.items():
            if name == block:
                return pid
        new_id = max(self.palette.keys(), default=-1) + 1
        if new_id > 255:
            raise OverflowError(
                "Palette exceeded 255 entries. Consider using int array storage."
            )
        self.palette[new_id] = block
        return new_id

    def palette_reverse(self) -> dict[str, int]:
        """Return a reverse palette mapping: block_state_string -> index."""
        return {v: k for k, v in self.palette.items()}

    @property
    def volume(self) -> int:
        """Total number of blocks in the schematic."""
        return self.width * self.height * self.length

    def block_count(self) -> dict[str, int]:
        """Count occurrences of each block type."""
        counts: dict[str, int] = {}
        for b in self.blocks:
            name = self.palette.get(b, "minecraft:air")
            counts[name] = counts.get(name, 0) + 1
        return counts
