"""Tests for schematic manipulation operations."""

from __future__ import annotations

import pytest

from schem.core.schematic import Schematic
from schem.core.operations import trim, crop, merge, replace_blocks, rotate, mirror, stack


def _make_schematic(
    width: int,
    height: int,
    length: int,
    palette: dict[int, str] | None = None,
    fill: int = 0,
) -> Schematic:
    """Helper to create a schematic filled with a single palette ID."""
    if palette is None:
        palette = {0: "minecraft:air", 1: "minecraft:stone"}
    blocks = bytearray([fill] * (width * height * length))
    return Schematic(width=width, height=height, length=length, palette=palette, blocks=blocks)


def _set_block(schem: Schematic, x: int, y: int, z: int, palette_id: int) -> None:
    """Set a block in a schematic by palette ID."""
    idx = y * schem.length * schem.width + z * schem.width + x
    schem.blocks[idx] = palette_id


def _get_block_name(schem: Schematic, x: int, y: int, z: int) -> str:
    """Get block name at position."""
    idx = y * schem.length * schem.width + z * schem.width + x
    return schem.palette.get(schem.blocks[idx], "minecraft:air")


class TestTrim:
    def test_trim_removes_air_padding(self):
        """Build a 10x10x10 with blocks only at (3,3,3)-(6,6,6), trim gives 4x4x4."""
        schem = _make_schematic(10, 10, 10)
        # Fill region (3,3,3) to (6,6,6) with stone
        for y in range(3, 7):
            for z in range(3, 7):
                for x in range(3, 7):
                    _set_block(schem, x, y, z, 1)

        result = trim(schem)
        assert result.width == 4
        assert result.height == 4
        assert result.length == 4

        # Every block in the result should be stone
        for y in range(4):
            for z in range(4):
                for x in range(4):
                    assert _get_block_name(result, x, y, z) == "minecraft:stone"

    def test_trim_all_air(self):
        """An all-air schematic trims to 1x1x1."""
        schem = _make_schematic(5, 5, 5)
        result = trim(schem)
        assert result.width == 1
        assert result.height == 1
        assert result.length == 1
        assert _get_block_name(result, 0, 0, 0) == "minecraft:air"

    def test_trim_preserves_block_entities(self):
        """Block entities within the trimmed region are preserved with adjusted positions."""
        schem = _make_schematic(10, 10, 10)
        _set_block(schem, 5, 5, 5, 1)
        schem.block_entities[(5, 5, 5)] = {"id": "minecraft:chest", "Items": []}

        result = trim(schem)
        assert result.width == 1
        assert result.height == 1
        assert result.length == 1
        assert (0, 0, 0) in result.block_entities
        assert result.block_entities[(0, 0, 0)]["id"] == "minecraft:chest"


class TestCrop:
    def test_crop_subregion(self):
        """Extract a known sub-region, check dimensions and blocks."""
        schem = _make_schematic(10, 10, 10)
        # Place a stone block at (5, 5, 5)
        _set_block(schem, 5, 5, 5, 1)

        result = crop(schem, 4, 4, 4, 6, 6, 6)
        assert result.width == 3
        assert result.height == 3
        assert result.length == 3
        # The stone block should be at (1, 1, 1) in the cropped region
        assert _get_block_name(result, 1, 1, 1) == "minecraft:stone"
        # Surrounding blocks should be air
        assert _get_block_name(result, 0, 0, 0) == "minecraft:air"

    def test_crop_out_of_bounds_clamps(self):
        """Don't crash if crop extends past edges — clamp to valid range."""
        schem = _make_schematic(5, 5, 5)
        _set_block(schem, 4, 4, 4, 1)

        # Request region that extends past all edges
        result = crop(schem, 3, 3, 3, 10, 10, 10)
        # Should clamp to (3,3,3)-(4,4,4)
        assert result.width == 2
        assert result.height == 2
        assert result.length == 2
        # Stone at (4,4,4) in original -> (1,1,1) in cropped
        assert _get_block_name(result, 1, 1, 1) == "minecraft:stone"

    def test_crop_preserves_block_entities(self):
        """Block entities within the crop region transfer with adjusted positions."""
        schem = _make_schematic(10, 10, 10)
        _set_block(schem, 3, 3, 3, 1)
        schem.block_entities[(3, 3, 3)] = {"id": "minecraft:sign"}
        # Entity outside crop region
        schem.block_entities[(0, 0, 0)] = {"id": "minecraft:chest"}

        result = crop(schem, 2, 2, 2, 5, 5, 5)
        # (3,3,3) -> (1,1,1) in cropped
        assert (1, 1, 1) in result.block_entities
        assert result.block_entities[(1, 1, 1)]["id"] == "minecraft:sign"
        # (0,0,0) is outside the crop region
        assert (0, 0, 0) not in result.block_entities or \
            result.block_entities.get((0, 0, 0), {}).get("id") != "minecraft:chest"


class TestMerge:
    def test_merge_overlay_replaces(self):
        """Overlay non-air blocks overwrite base blocks."""
        base = _make_schematic(3, 3, 3, fill=1)  # all stone
        overlay = _make_schematic(3, 3, 3)  # all air
        # Place a single diamond block in overlay at (1,1,1)
        overlay.palette[2] = "minecraft:diamond_block"
        _set_block(overlay, 1, 1, 1, 2)

        result = merge(base, overlay, 0, 0, 0)
        assert result.width == 3
        assert result.height == 3
        assert result.length == 3
        # Diamond replaced stone at (1,1,1)
        assert _get_block_name(result, 1, 1, 1) == "minecraft:diamond_block"
        # Other positions still stone
        assert _get_block_name(result, 0, 0, 0) == "minecraft:stone"

    def test_merge_expands_dimensions(self):
        """If overlay at offset extends past base, output grows."""
        base = _make_schematic(3, 3, 3, fill=1)  # 3x3x3 stone
        overlay = _make_schematic(3, 3, 3)
        overlay.palette[2] = "minecraft:gold_block"
        _set_block(overlay, 2, 2, 2, 2)

        # Place overlay at offset (2, 2, 2) — will extend to (4,4,4) which exceeds base
        result = merge(base, overlay, 2, 2, 2)
        assert result.width == 5
        assert result.height == 5
        assert result.length == 5
        # Gold block at (2+2, 2+2, 2+2) = (4, 4, 4)
        assert _get_block_name(result, 4, 4, 4) == "minecraft:gold_block"
        # Original stone at (0,0,0) still there
        assert _get_block_name(result, 0, 0, 0) == "minecraft:stone"

    def test_merge_air_does_not_overwrite(self):
        """Air blocks in overlay do NOT replace base blocks."""
        base = _make_schematic(3, 3, 3, fill=1)  # all stone
        overlay = _make_schematic(3, 3, 3)  # all air

        result = merge(base, overlay, 0, 0, 0)
        # Base stone should remain everywhere
        for y in range(3):
            for z in range(3):
                for x in range(3):
                    assert _get_block_name(result, x, y, z) == "minecraft:stone"


class TestReplaceBlocks:
    def test_replace_blocks(self):
        """Replace stone with granite, verify counts."""
        palette = {0: "minecraft:air", 1: "minecraft:stone", 2: "minecraft:dirt"}
        schem = _make_schematic(3, 3, 3, palette=palette)
        # Place stone in a few spots
        _set_block(schem, 0, 0, 0, 1)
        _set_block(schem, 1, 0, 0, 1)
        _set_block(schem, 2, 0, 0, 2)

        result = replace_blocks(schem, "minecraft:stone", "minecraft:granite")
        assert _get_block_name(result, 0, 0, 0) == "minecraft:granite"
        assert _get_block_name(result, 1, 0, 0) == "minecraft:granite"
        assert _get_block_name(result, 2, 0, 0) == "minecraft:dirt"

    def test_replace_with_prefix(self):
        """'stone' matches 'minecraft:stone' (auto-prefix)."""
        palette = {0: "minecraft:air", 1: "minecraft:stone"}
        schem = _make_schematic(2, 2, 2, palette=palette, fill=1)

        result = replace_blocks(schem, "stone", "granite")
        # All blocks should now be minecraft:granite
        for y in range(2):
            for z in range(2):
                for x in range(2):
                    assert _get_block_name(result, x, y, z) == "minecraft:granite"

    def test_replace_does_not_match_substring(self):
        """'stone' should NOT match 'minecraft:stone_bricks'."""
        palette = {0: "minecraft:air", 1: "minecraft:stone", 2: "minecraft:stone_bricks"}
        schem = _make_schematic(2, 1, 1, palette=palette)
        _set_block(schem, 0, 0, 0, 1)  # stone
        _set_block(schem, 1, 0, 0, 2)  # stone_bricks

        result = replace_blocks(schem, "stone", "granite")
        assert _get_block_name(result, 0, 0, 0) == "minecraft:granite"
        assert _get_block_name(result, 1, 0, 0) == "minecraft:stone_bricks"

    def test_replace_no_match_returns_copy(self):
        """If old_block isn't found, return a clean copy unchanged."""
        palette = {0: "minecraft:air", 1: "minecraft:stone"}
        schem = _make_schematic(2, 2, 2, palette=palette, fill=1)

        result = replace_blocks(schem, "diamond_block", "gold_block")
        # All still stone
        for y in range(2):
            for z in range(2):
                for x in range(2):
                    assert _get_block_name(result, x, y, z) == "minecraft:stone"


class TestRotate:
    def test_rotate_y_90(self):
        """Check dimensions swap and a known block moves correctly.
        Y-axis 90 CW: new_x = length-1-z, new_z = x, width<->length swap.
        """
        # 4w x 2h x 3l
        palette = {0: "minecraft:air", 1: "minecraft:stone"}
        schem = _make_schematic(4, 2, 3, palette=palette)
        # Place stone at (0, 0, 0)
        _set_block(schem, 0, 0, 0, 1)

        result = rotate(schem, "y", 90)
        # New dimensions: width=length(3), height=height(2), length=width(4)
        assert result.width == 3
        assert result.height == 2
        assert result.length == 4
        # Block (0,0,0) -> new_x = 3-1-0 = 2, new_y = 0, new_z = 0
        assert _get_block_name(result, 2, 0, 0) == "minecraft:stone"

    def test_rotate_y_180(self):
        """Block at (0,0,0) moves to (w-1, 0, l-1) after 180 degrees."""
        palette = {0: "minecraft:air", 1: "minecraft:stone"}
        schem = _make_schematic(4, 2, 3, palette=palette)
        _set_block(schem, 0, 0, 0, 1)

        result = rotate(schem, "y", 180)
        # 180 on Y: dimensions stay the same (width/length same as original)
        assert result.width == 4
        assert result.height == 2
        assert result.length == 3
        # (0,0,0) -> (w-1, 0, l-1) = (3, 0, 2)
        assert _get_block_name(result, 3, 0, 2) == "minecraft:stone"

    def test_rotate_y_360_identity(self):
        """360 degree rotation returns identical schematic."""
        palette = {0: "minecraft:air", 1: "minecraft:stone"}
        schem = _make_schematic(3, 3, 3, palette=palette)
        _set_block(schem, 1, 2, 0, 1)

        result = rotate(schem, "y", 360)
        assert result.width == schem.width
        assert result.height == schem.height
        assert result.length == schem.length
        assert _get_block_name(result, 1, 2, 0) == "minecraft:stone"

    def test_rotate_invalid_axis(self):
        """Invalid axis raises ValueError."""
        schem = _make_schematic(2, 2, 2)
        with pytest.raises(ValueError, match="Axis must be"):
            rotate(schem, "w", 90)

    def test_rotate_non_90_degrees(self):
        """Non-multiple of 90 raises ValueError."""
        schem = _make_schematic(2, 2, 2)
        with pytest.raises(ValueError, match="multiple of 90"):
            rotate(schem, "y", 45)

    def test_rotate_preserves_block_entities(self):
        """Block entities get their positions transformed on rotation."""
        palette = {0: "minecraft:air", 1: "minecraft:stone"}
        schem = _make_schematic(4, 2, 3, palette=palette)
        _set_block(schem, 1, 0, 2, 1)
        schem.block_entities[(1, 0, 2)] = {"id": "minecraft:chest"}

        result = rotate(schem, "y", 90)
        # Y-axis 90: new_x = l-1-z = 3-1-2 = 0, new_y = 0, new_z = x = 1
        assert (0, 0, 1) in result.block_entities
        assert result.block_entities[(0, 0, 1)]["id"] == "minecraft:chest"


class TestMirror:
    def test_mirror_x(self):
        """Block at (0,y,z) moves to (w-1,y,z)."""
        palette = {0: "minecraft:air", 1: "minecraft:stone"}
        schem = _make_schematic(5, 3, 3, palette=palette)
        _set_block(schem, 0, 1, 1, 1)

        result = mirror(schem, "x")
        assert result.width == 5
        assert _get_block_name(result, 4, 1, 1) == "minecraft:stone"
        assert _get_block_name(result, 0, 1, 1) == "minecraft:air"

    def test_mirror_z(self):
        """Block at (x,y,0) moves to (x,y,l-1)."""
        palette = {0: "minecraft:air", 1: "minecraft:stone"}
        schem = _make_schematic(3, 3, 5, palette=palette)
        _set_block(schem, 1, 1, 0, 1)

        result = mirror(schem, "z")
        assert _get_block_name(result, 1, 1, 4) == "minecraft:stone"
        assert _get_block_name(result, 1, 1, 0) == "minecraft:air"

    def test_mirror_y(self):
        """Block at (x,0,z) moves to (x,h-1,z)."""
        palette = {0: "minecraft:air", 1: "minecraft:stone"}
        schem = _make_schematic(3, 5, 3, palette=palette)
        _set_block(schem, 1, 0, 1, 1)

        result = mirror(schem, "y")
        assert _get_block_name(result, 1, 4, 1) == "minecraft:stone"
        assert _get_block_name(result, 1, 0, 1) == "minecraft:air"

    def test_mirror_invalid_axis(self):
        """Invalid axis raises ValueError."""
        schem = _make_schematic(2, 2, 2)
        with pytest.raises(ValueError, match="Axis must be"):
            mirror(schem, "q")

    def test_mirror_preserves_block_entities(self):
        """Block entities get their positions mirrored."""
        palette = {0: "minecraft:air", 1: "minecraft:stone"}
        schem = _make_schematic(5, 3, 3, palette=palette)
        _set_block(schem, 1, 1, 1, 1)
        schem.block_entities[(1, 1, 1)] = {"id": "minecraft:barrel"}

        result = mirror(schem, "x")
        # x=1 -> w-1-1 = 3
        assert (3, 1, 1) in result.block_entities
        assert result.block_entities[(3, 1, 1)]["id"] == "minecraft:barrel"

    def test_mirror_double_is_identity(self):
        """Mirroring twice returns the original."""
        palette = {0: "minecraft:air", 1: "minecraft:stone"}
        schem = _make_schematic(4, 3, 5, palette=palette)
        _set_block(schem, 1, 2, 3, 1)

        result = mirror(mirror(schem, "x"), "x")
        assert _get_block_name(result, 1, 2, 3) == "minecraft:stone"


class TestStack:
    def test_stack_y_axis(self):
        """3x3x3 stacked 3 times along Y -> 3x9x3."""
        palette = {0: "minecraft:air", 1: "minecraft:stone"}
        schem = _make_schematic(3, 3, 3, palette=palette, fill=1)

        result = stack(schem, 3, "y")
        assert result.width == 3
        assert result.height == 9
        assert result.length == 3
        # All blocks should be stone (no gap)
        for y in range(9):
            for z in range(3):
                for x in range(3):
                    assert _get_block_name(result, x, y, z) == "minecraft:stone"

    def test_stack_with_gap(self):
        """3x3x3 stacked 2 times along X with gap 2 -> 8x3x3."""
        palette = {0: "minecraft:air", 1: "minecraft:stone"}
        schem = _make_schematic(3, 3, 3, palette=palette, fill=1)

        result = stack(schem, 2, "x", gap=2)
        assert result.width == 8  # 3 + 2 + 3
        assert result.height == 3
        assert result.length == 3
        # First copy: x=0..2 should be stone
        assert _get_block_name(result, 0, 0, 0) == "minecraft:stone"
        assert _get_block_name(result, 2, 0, 0) == "minecraft:stone"
        # Gap: x=3..4 should be air
        assert _get_block_name(result, 3, 0, 0) == "minecraft:air"
        assert _get_block_name(result, 4, 0, 0) == "minecraft:air"
        # Second copy: x=5..7 should be stone
        assert _get_block_name(result, 5, 0, 0) == "minecraft:stone"
        assert _get_block_name(result, 7, 0, 0) == "minecraft:stone"

    def test_stack_count_1(self):
        """Count of 1 returns same dimensions."""
        palette = {0: "minecraft:air", 1: "minecraft:stone"}
        schem = _make_schematic(3, 3, 3, palette=palette, fill=1)

        result = stack(schem, 1, "z")
        assert result.width == 3
        assert result.height == 3
        assert result.length == 3

    def test_stack_z_axis(self):
        """2x2x2 stacked 3 times along Z with gap 1 -> 2x2x8."""
        palette = {0: "minecraft:air", 1: "minecraft:stone"}
        schem = _make_schematic(2, 2, 2, palette=palette, fill=1)

        result = stack(schem, 3, "z", gap=1)
        assert result.width == 2
        assert result.height == 2
        assert result.length == 8  # 2+1+2+1+2
        # Middle gap at z=2
        assert _get_block_name(result, 0, 0, 2) == "minecraft:air"
        # Second copy starts at z=3
        assert _get_block_name(result, 0, 0, 3) == "minecraft:stone"

    def test_stack_invalid_axis(self):
        """Invalid axis raises ValueError."""
        schem = _make_schematic(2, 2, 2)
        with pytest.raises(ValueError, match="Axis must be"):
            stack(schem, 2, "w")

    def test_stack_invalid_count(self):
        """Count < 1 raises ValueError."""
        schem = _make_schematic(2, 2, 2)
        with pytest.raises(ValueError, match="Count must be"):
            stack(schem, 0, "y")

    def test_stack_preserves_block_entities(self):
        """Block entities are duplicated into each copy at the correct offset."""
        palette = {0: "minecraft:air", 1: "minecraft:stone"}
        schem = _make_schematic(3, 3, 3, palette=palette, fill=1)
        schem.block_entities[(1, 1, 1)] = {"id": "minecraft:chest"}

        result = stack(schem, 2, "y", gap=0)
        # First copy at (1, 1, 1)
        assert (1, 1, 1) in result.block_entities
        # Second copy at (1, 1+3, 1) = (1, 4, 1)
        assert (1, 4, 1) in result.block_entities
        assert result.block_entities[(1, 4, 1)]["id"] == "minecraft:chest"


class TestRotateBlockStates:
    def test_rotate_updates_palette_facing(self):
        """Rotation updates facing properties in the palette."""
        palette = {0: "minecraft:air", 1: "minecraft:oak_stairs[facing=north,half=bottom,shape=straight]"}
        schem = _make_schematic(3, 3, 3, palette=palette, fill=1)

        result = rotate(schem, "y", 90)
        # After Y-axis 90 CW, north -> east
        stair_state = None
        for state in result.palette.values():
            if "oak_stairs" in state:
                stair_state = state
                break
        assert stair_state is not None
        assert "facing=east" in stair_state

    def test_rotate_plain_blocks_unchanged(self):
        """Blocks with no directional properties stay the same in palette."""
        palette = {0: "minecraft:air", 1: "minecraft:stone"}
        schem = _make_schematic(3, 3, 3, palette=palette, fill=1)

        result = rotate(schem, "y", 90)
        assert "minecraft:stone" in result.palette.values()
