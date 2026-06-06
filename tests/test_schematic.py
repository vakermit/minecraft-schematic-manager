"""Tests for the core Schematic data structure."""

from __future__ import annotations

import pytest

from schem.core.schematic import Schematic
from schem.core.types import BlockState


class TestSchematic:
    def test_create_empty(self) -> None:
        s = Schematic(width=2, height=2, length=2, palette={0: "minecraft:air"})
        assert s.volume == 8
        assert len(s.blocks) == 8
        assert all(b == 0 for b in s.blocks)

    def test_create_with_mismatched_blocks_raises(self) -> None:
        with pytest.raises(ValueError, match="does not match dimensions"):
            Schematic(
                width=2, height=2, length=2,
                palette={0: "minecraft:air"},
                blocks=bytearray(10),
            )

    def test_index_calculation(self) -> None:
        s = Schematic(width=4, height=3, length=5, palette={0: "minecraft:air"})
        # YZX order: y * length * width + z * width + x
        assert s.index(0, 0, 0) == 0
        assert s.index(1, 0, 0) == 1
        assert s.index(0, 0, 1) == 4  # z=1: z * width = 1 * 4
        assert s.index(0, 1, 0) == 20  # y=1: y * length * width = 1 * 5 * 4

    def test_index_out_of_bounds_raises(self) -> None:
        s = Schematic(width=3, height=3, length=3, palette={0: "minecraft:air"})
        with pytest.raises(IndexError):
            s.index(3, 0, 0)
        with pytest.raises(IndexError):
            s.index(-1, 0, 0)

    def test_set_and_get_block(self) -> None:
        s = Schematic(width=3, height=3, length=3, palette={0: "minecraft:air"})
        s.set_block(1, 1, 1, "minecraft:stone")
        assert s.get_block(1, 1, 1) == "minecraft:stone"
        assert s.get_block(0, 0, 0) == "minecraft:air"

    def test_palette_grows(self) -> None:
        s = Schematic(width=2, height=1, length=1, palette={0: "minecraft:air"})
        s.set_block(0, 0, 0, "minecraft:stone")
        s.set_block(1, 0, 0, "minecraft:dirt")
        assert len(s.palette) == 3
        assert s.get_block(0, 0, 0) == "minecraft:stone"
        assert s.get_block(1, 0, 0) == "minecraft:dirt"

    def test_block_count(self, simple_schematic: Schematic) -> None:
        counts = simple_schematic.block_count()
        assert counts["minecraft:stone"] == 9
        assert counts["minecraft:air"] == 18

    def test_palette_reverse(self) -> None:
        s = Schematic(
            width=1, height=1, length=1,
            palette={0: "minecraft:air", 1: "minecraft:stone"},
        )
        rev = s.palette_reverse()
        assert rev["minecraft:air"] == 0
        assert rev["minecraft:stone"] == 1


class TestBlockState:
    def test_simple_name(self) -> None:
        bs = BlockState.from_string("minecraft:stone")
        assert bs.name == "minecraft:stone"
        assert bs.properties == {}
        assert str(bs) == "minecraft:stone"

    def test_with_properties(self) -> None:
        bs = BlockState.from_string("minecraft:oak_stairs[facing=north,half=top]")
        assert bs.name == "minecraft:oak_stairs"
        assert bs.properties == {"facing": "north", "half": "top"}

    def test_to_string_sorted_properties(self) -> None:
        bs = BlockState(name="minecraft:test", properties={"z": "1", "a": "2"})
        assert str(bs) == "minecraft:test[a=2,z=1]"

    def test_frozen(self) -> None:
        bs = BlockState.from_string("minecraft:stone")
        with pytest.raises(Exception):
            bs.name = "something_else"  # type: ignore
