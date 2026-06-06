"""Tests for block state rotation logic."""

from __future__ import annotations

import pytest

from schem.core.block_rotation import rotate_block_state


class TestFacingRotation:
    def test_facing_north_rotates_to_east(self):
        """Y-axis 1 step CW: north -> east."""
        result = rotate_block_state(
            "minecraft:oak_stairs[facing=north,half=bottom,shape=straight]",
            "y", 1,
        )
        assert "facing=east" in result

    def test_facing_full_cycle(self):
        """4 steps on Y-axis returns to original facing."""
        original = "minecraft:oak_stairs[facing=north,half=bottom,shape=straight]"
        result = rotate_block_state(original, "y", 4)
        assert result == original

    def test_facing_south_y_2_steps(self):
        """Y-axis 2 steps: south -> north."""
        result = rotate_block_state("minecraft:chest[facing=south]", "y", 2)
        assert "facing=north" in result

    def test_facing_west_y_1_step(self):
        """Y-axis 1 step CW: west -> north."""
        result = rotate_block_state("minecraft:furnace[facing=west]", "y", 1)
        assert "facing=north" in result


class TestAxisRotation:
    def test_axis_x_becomes_z(self):
        """Y-axis rotation: log axis x -> z."""
        result = rotate_block_state("minecraft:oak_log[axis=x]", "y", 1)
        assert "axis=z" in result

    def test_axis_z_becomes_x(self):
        """Y-axis rotation: log axis z -> x."""
        result = rotate_block_state("minecraft:oak_log[axis=z]", "y", 1)
        assert "axis=x" in result

    def test_axis_y_stays_on_y_rotation(self):
        """Y-axis rotation: log axis y stays y."""
        result = rotate_block_state("minecraft:oak_log[axis=y]", "y", 1)
        assert "axis=y" in result

    def test_axis_x_rotation_y_to_z(self):
        """X-axis rotation: axis y -> z."""
        result = rotate_block_state("minecraft:oak_log[axis=y]", "x", 1)
        assert "axis=z" in result

    def test_axis_z_rotation_x_to_y(self):
        """Z-axis rotation: axis x -> y."""
        result = rotate_block_state("minecraft:oak_log[axis=x]", "z", 1)
        assert "axis=y" in result


class TestRotationProperty:
    def test_rotation_sign_0_becomes_4(self):
        """Standing sign Y-axis 1 step: rotation 0 -> 4."""
        result = rotate_block_state("minecraft:oak_sign[rotation=0]", "y", 1)
        assert "rotation=4" in result

    def test_rotation_sign_12_becomes_0(self):
        """Standing sign Y-axis 1 step: rotation 12 -> 0 (wraps)."""
        result = rotate_block_state("minecraft:oak_sign[rotation=12]", "y", 1)
        assert "rotation=0" in result

    def test_rotation_sign_x_axis_unchanged(self):
        """Standing sign does not rotate on X-axis."""
        result = rotate_block_state("minecraft:oak_sign[rotation=5]", "x", 1)
        assert "rotation=5" in result

    def test_rotation_sign_z_axis_unchanged(self):
        """Standing sign does not rotate on Z-axis."""
        result = rotate_block_state("minecraft:oak_sign[rotation=7]", "z", 2)
        assert "rotation=7" in result


class TestNoProperties:
    def test_no_properties_unchanged(self):
        """A plain block without properties passes through unchanged."""
        result = rotate_block_state("minecraft:stone", "y", 1)
        assert result == "minecraft:stone"

    def test_no_directional_properties_unchanged(self):
        """Blocks with only non-directional properties stay the same."""
        original = "minecraft:oak_slab[type=bottom,waterlogged=false]"
        result = rotate_block_state(original, "y", 1)
        assert result == original


class TestStairShape:
    def test_stair_shape_rotates(self):
        """inner_left -> inner_right on odd Y-axis steps."""
        result = rotate_block_state(
            "minecraft:oak_stairs[facing=north,half=bottom,shape=inner_left]",
            "y", 1,
        )
        assert "shape=inner_right" in result

    def test_stair_shape_even_steps_unchanged(self):
        """shape stays on even steps."""
        result = rotate_block_state(
            "minecraft:oak_stairs[facing=north,half=bottom,shape=inner_left]",
            "y", 2,
        )
        assert "shape=inner_left" in result

    def test_stair_shape_outer_rotates(self):
        """outer_left -> outer_right on odd Y steps."""
        result = rotate_block_state(
            "minecraft:oak_stairs[facing=east,half=top,shape=outer_left]",
            "y", 3,
        )
        assert "shape=outer_right" in result

    def test_stair_shape_straight_unchanged(self):
        """straight stays straight regardless of steps."""
        result = rotate_block_state(
            "minecraft:oak_stairs[facing=south,half=bottom,shape=straight]",
            "y", 1,
        )
        assert "shape=straight" in result


class TestSixDirectionalFacing:
    def test_6dir_facing_up_stays_on_y_rotation(self):
        """up/down unaffected by Y-axis rotation."""
        result = rotate_block_state("minecraft:dropper[facing=up]", "y", 1)
        assert "facing=up" in result

    def test_6dir_facing_down_stays_on_y_rotation(self):
        """down unaffected by Y-axis rotation."""
        result = rotate_block_state("minecraft:dispenser[facing=down]", "y", 3)
        assert "facing=down" in result

    def test_6dir_facing_north_x_rotation(self):
        """X-axis rotation: north -> down."""
        result = rotate_block_state("minecraft:dropper[facing=north]", "x", 1)
        assert "facing=down" in result

    def test_6dir_facing_east_z_rotation(self):
        """Z-axis rotation: east -> down."""
        result = rotate_block_state("minecraft:piston[facing=east]", "z", 1)
        assert "facing=down" in result


class TestZeroSteps:
    def test_zero_steps_is_identity(self):
        """0 steps returns original string unchanged."""
        original = "minecraft:oak_stairs[facing=north,half=bottom,shape=inner_left]"
        result = rotate_block_state(original, "y", 0)
        assert result == original

    def test_four_steps_is_identity(self):
        """4 steps (full rotation) returns original."""
        original = "minecraft:oak_log[axis=x]"
        result = rotate_block_state(original, "y", 4)
        assert result == original


class TestNonDirectionalPropertiesPreserved:
    def test_waterlogged_preserved(self):
        """Non-directional properties pass through untouched."""
        result = rotate_block_state(
            "minecraft:oak_stairs[facing=north,half=bottom,shape=straight,waterlogged=true]",
            "y", 1,
        )
        assert "waterlogged=true" in result
        assert "facing=east" in result

    def test_half_property_preserved(self):
        """half=bottom/top preserved on Y rotation."""
        result = rotate_block_state(
            "minecraft:oak_stairs[facing=west,half=top,shape=straight]",
            "y", 1,
        )
        assert "half=top" in result
